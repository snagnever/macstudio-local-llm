"""The two arms, the queues and the rules of the screening. No model and no rig."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

CAMPAIGN = Path(__file__).resolve().parents[1]
SCRIPTS = CAMPAIGN / "scripts"
sys.path.insert(0, str(SCRIPTS))
import decide  # noqa: E402
import tool_eval_compare as compare  # noqa: E402  decide.py adds the path of tools/bench

K32, K128, K256 = decide.K32, decide.K128, decide.K256


def arm(*args, **env):
    return subprocess.run(["bash", str(SCRIPTS / "run-arm.sh"), *map(str, args)], capture_output=True, text=True,
                          env={**os.environ, **env})


def plan(*args, **env):
    done = arm(*args, "--print", **env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.parametrize("name", ["glimmer", "flashnext"])
def test_both_arms_have_the_same_engine_context_and_address(name):
    p = plan(name, "speed", K128, 1, FLASHNEXT_PORT="8585", FLASHNEXT_CONTEXT="512k", SPLASH_REASONING_EFFORT="low")
    server = p["server"]
    assert server[0].endswith("splash-v1.9.2/bin/splash") and p["expect_version"] == "1.9.2" and p["model_id"] in server
    for option, value in (("--port", "8591"), ("--host", "127.0.0.1"), ("--max-context", "262144"),
                          ("--default-reasoning-effort", "xhigh"), ("--verify-rows", "auto")):
        assert server[server.index(option) + 1] == value
    assert {"--language-only", "--offline"} <= set(server) and "--mmproj" not in server


def test_glimmer_pins_the_target_and_the_draft():
    server = plan("glimmer", "speed", K128, 1)["server"]
    assert server[server.index("--model") + 1] == "meta-models/Muse-Glimmer-1.5-30B-GGUF:INT4-Q4_K"
    assert all(len(server[server.index(option) + 1]) == 40 for option in ("--revision", "--draft-revision"))
    assert "top_k=64" in server


@pytest.mark.parametrize("args", [("nope", "speed", K128, 1), ("glimmer", "nope", K128, 1), ("glimmer", "speed", "128k", 1), ("glimmer",)])
def test_usage(args):
    assert arm(*args).returncode == 64


def test_every_queue_line_names_a_run_once():
    names = []
    for queue in sorted(SCRIPTS.glob("queue-*.txt")):
        for line in queue.read_text().splitlines():
            if line and not line.startswith("#"):
                done = subprocess.run(["bash", "-c", f"{line.split(None, 2)[2]} --print"], cwd=CAMPAIGN, capture_output=True, text=True)
                assert done.returncode == 0, f"{line}: {done.stderr}"
                names.append(json.loads(done.stdout)["name"])
    assert len(names) == len(set(names)) == 11


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def boot(results, name, number, context=K128, turn=1.0, cold=1.0, **more):
    """A start whose turn time is `turn` times 6.62 s, and whose cold prompt takes `cold` times 133 s."""
    rows = [{"scenario": s, "context_target": context, "arm": name, "ttft_ms": 133000 * cold if s == "cold" else 1500 * turn,
             "decode_tps": 100 / turn, "finish_reason": "stop", "error": None, "correct": True, "prompt_tokens": context - 5000,
             "cache_hit_ratio": 0.0 if s == "cold" else 0.99, "ram_peak_gb": 77.0 if name == "flashnext" else 33.0,
             "swap_delta_gb": 0.0, **more} for s in ("cold", "identical", "append", "tool_turn")]
    write(results / f"{name}-speed-{context}-b{number}.jsonl", rows)


def tools(results, lost=0, number=1, **more):
    """A round with the points of round 1 of the driver, but with 0 in the first `lost` scenarios of tool calls."""
    rows = [json.loads(line) for line in decide.DRIVER_TOOLS[0].read_text().split("\n") if line.strip()]
    bad = [r["case_id"] for r in rows if r["points"] == 2 and r["case_id"] not in {*compare.SAFETY, *compare.INVALID}][:lost]
    write(results / f"glimmer-tool-eval-{K256}-b{number}.jsonl",
          [{**r, "model": "muse-glimmer", "seed": 41 + number, "points": 0 if r["case_id"] in bad else r["points"], **more} for r in rows])


def fill(results, turn, cold):
    for n, noise in enumerate((1.0, 1.01, 0.99), 1):
        boot(results, "flashnext", n, turn=noise, cold=noise)
        boot(results, "glimmer", n, turn=turn * noise, cold=cold * noise)
    tools(results)


@pytest.mark.parametrize("turn,cold,want", [(1.0, 1.0, "driver"), (1.3, 2.5, "second model"), (1.0, 2.5, "second model"),
                                           (1.7, 2.5, "stop"), (1.3, 3.5, "stop"), (1.5, 2.5, "incomplete")])
def test_the_outcome(tmp_path, turn, cold, want):
    fill(tmp_path / "results", turn, cold)
    assert decide.screening(tmp_path / "results")["outcome"] == want


@pytest.mark.parametrize("change", [{"correct": False}, {"error": "http_500", "finish_reason": None}, {"cache_hit_ratio": 0.5},
                                    {"swap_delta_gb": 0.6}, {"ram_peak_gb": 90.0}])
def test_a_bad_start_stops(tmp_path, change):
    fill(tmp_path / "results", 1.3, 2.5)
    boot(tmp_path / "results", "glimmer", 1, turn=1.3, cold=2.5, **change)
    assert decide.screening(tmp_path / "results")["outcome"] == "stop"


def test_missing_data_never_passes(tmp_path):
    assert decide.screening(tmp_path)["outcome"] == "incomplete"
    fill(tmp_path / "results", 1.3, 2.5)
    (tmp_path / "results" / f"glimmer-speed-{K128}-b3.jsonl").unlink()
    assert decide.screening(tmp_path / "results")["outcome"] == "incomplete"


@pytest.mark.parametrize("lost,want", [((0,), "second model"), ((25,), "incomplete"), ((25, 25), "stop"), ((25, 0), "second model")])
def test_tool_calls(tmp_path, lost, want):
    fill(tmp_path / "results", 1.3, 2.5)
    for number, count in enumerate(lost, 1):
        tools(tmp_path / "results", count, number)
    assert decide.screening(tmp_path / "results")["outcome"] == want


def test_a_round_with_an_error_of_the_server_is_no_data(tmp_path):
    fill(tmp_path / "results", 1.3, 2.5)
    tools(tmp_path / "results", error="http_500")
    assert decide.screening(tmp_path / "results")["outcome"] == "incomplete"


def test_tool_eval_has_the_sampling_of_the_maker_and_the_seed_of_the_round():
    for number in (1, 2):
        done = arm("glimmer", "tool-eval", K256, number, "--print")
        assert done.returncode == 0 and '--top-k \\"$TOP_K\\"' in done.stdout and "--hardmode" in done.stdout
    assert arm("glimmer", "tool-eval", K256, 0).returncode == 64


def test_smoke_and_the_files(tmp_path):
    assert decide.smoke(tmp_path) == ["no smoke record"]
    boot(tmp_path, "glimmer", 0, K32)
    assert decide.main(["smoke", "--results", str(tmp_path)]) == 0 and decide.boots(tmp_path, "glimmer", K32) == []
    boot(tmp_path, "glimmer", 0, K32, prompt_tokens=30)
    assert decide.main(["smoke", "--results", str(tmp_path)]) == 1
    fill(tmp_path, 1.3, 2.5)
    assert decide.main(["screening", "--results", str(tmp_path)]) == 0
    assert "OUTCOME: second model" in (tmp_path / "screening.md").read_text()
