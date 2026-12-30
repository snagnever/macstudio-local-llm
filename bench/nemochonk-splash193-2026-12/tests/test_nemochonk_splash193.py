"""The two arms, the queues and the comparison. No model and no rig."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

CAMPAIGN = Path(__file__).resolve().parents[1]
SCRIPTS = CAMPAIGN / "scripts"
sys.path.insert(0, str(SCRIPTS))
import compare  # noqa: E402
import draft_stats  # noqa: E402
import ready  # noqa: E402

K32, K128, K256 = compare.K32, compare.K128, compare.K256
PACK = "mlx-community-NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp-a4c320e9bbdc8185075ba58cf82cf51c6d71ca73"


def arm(*args, **env):
    return subprocess.run(["/bin/bash", str(SCRIPTS / "run-arm.sh"), *map(str, args)], capture_output=True, text=True, env={**os.environ, **env})


def plan(*args, **env):
    done = arm(*args, "--print", **env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def option(words, name):
    return words[words.index(name) + 1]


@pytest.mark.parametrize("name,version", [("splash", "1.9.3"), ("omlx", "0.8.9")])
def test_both_arms_have_the_same_model_name_address_and_sampling(name, version):
    for probe in ("speed", "decode"):
        p = plan(name, probe, K128, 1, NEMOCHONK_PORT="8000", OMLX_PORT="8000", SPLASH_REASONING_EFFORT="low")
        assert p["expect_version"] == version and p["server"][0].endswith(f"{name}-v{version}/bin/{name}")
        assert (p["model_id"], option(p["server"], "--port"), option(p["server"], "--host")) == ("nemochonk-original", "8591", "127.0.0.1")
        assert "--temperature 1.0 --top-p 1.0 --top-k 0 --min-p 0.005" in p["run"] and "ready.py" in p["ready_check"]
        assert probe == "decode" or "--repeat 1 " in p["run"]  # as the recorded driver


def test_splash_serves_the_pack_of_the_slot_with_the_draft_at_its_revision():
    server = plan("splash", "speed", K128, 1)["server"]
    assert option(server, "--model-dir").endswith(f"/nemochonk/weights/original/{PACK}")
    assert option(server, "--draft-model").endswith("DFlash2/snapshots/9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6")
    assert option(server, "--default-reasoning-effort") == "high" and option(server, "--max-context") == "262144"
    assert {"--offline", "--language-only", "min_p=0.005", "top_p=1.0", "top_k=0", "temperature=1.0"} <= set(server)


def test_omlx_never_uses_the_state_folder_of_the_slot():
    server = plan("omlx", "speed", K128, 1)["server"]
    assert "/logs/omlx-state/omlx-speed-131072-b1-" in option(server, "--base-path")
    assert not any(".cache/local-llms/nemochonk-omlx" in word for word in server)


@pytest.mark.parametrize("args", [("nope", "speed", K128, 1), ("omlx", "nope", K128, 1), ("omlx", "speed", "128k", 1), ("omlx",)])
def test_usage(args):
    assert arm(*args).returncode == 64


def test_every_queue_line_names_a_run_once_and_the_comparison_reads_them():
    names = []
    for queue in sorted(SCRIPTS.glob("queue-*.txt")):
        for line in queue.read_text().splitlines():
            if line and not line.startswith("#"):
                done = subprocess.run(["/bin/bash", "-c", f"{line.split(None, 2)[2]} --print"], cwd=CAMPAIGN, capture_output=True, text=True)
                assert done.returncode == 0, f"{line}: {done.stderr}"
                names.append(json.loads(done.stdout)["name"])
    want = [f"{a}-speed-{c}-b{n}" for a in ("omlx", "splash") for c, starts in compare.STARTS.items() for n in range(1, starts + 1)]
    want += [f"{a}-decode-{K128}-b{n}" for a in ("omlx", "splash") for n in (1, 2)] + [f"{a}-speed-{K32}-b0" for a in ("omlx", "splash")]
    assert sorted(names) == sorted(want)


@pytest.mark.parametrize("arm_name,window,want", [("omlx", 262144, 0), ("omlx", 32768, 1), ("splash", None, 0)])
def test_ready(monkeypatch, arm_name, window, want):
    answers = {"chat/completions": {"usage": {"completion_tokens": 5}},
               "models/status": {"models": [{"id": PACK, "model_alias": "nemochonk-original", "max_context_window": window}]}}
    monkeypatch.setattr(ready, "call", lambda url, body=None: answers[url.split("/v1/")[1]])
    assert len(ready.problems(arm_name, "http://x/v1", "nemochonk-original")) == want


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def boot(results, name, number, context, turn=1.0, **more):
    """A start whose turn takes `turn` times 6.6 s."""
    write(results / f"{name}-speed-{context}-b{number}.jsonl",
          [{"scenario": s, "context_target": context, "arm": name, "ttft_ms": 136000 if s == "cold" else 1500 * turn, "decode_tps": 100 / turn,
            "finish_reason": "stop", "error": None, "correct": True, "prompt_tokens": context - 5000,
            "cache_hit_ratio": 0.0 if s == "cold" else 0.99, "ram_peak_gb": 71.0, "swap_delta_gb": 0.0, **more}
           for s in ("cold", "identical", "append", "tool_turn")])


def text(results, name, number, tps, tokens=1001):
    write(results / f"{name}-decode-{K128}-b{number}.jsonl",
          [{"record_type": "decode", "context": c, "task": f"t{t}", "rep": r, "error": None, "completion_tokens": tokens,
            "decode_s": 1000 / (tps * (1 + t / 100)), "ram_peak_gb": 72.0, "swap_delta_gb": 0.0} for c in (K32, K128) for r in (0, 1) for t in range(8)])


def fill(results, turn128, turn32=None):
    for context, starts in compare.STARTS.items():
        for n, noise in zip(range(1, starts + 1), (1.0, 1.01, 0.99)):
            boot(results, "omlx", n, context, noise)
            boot(results, "splash", n, context, noise * (turn32 or turn128 if context == K32 else turn128))
    for n in (1, 2):
        text(results, "omlx", n, 80)
        text(results, "splash", n, 100)


@pytest.mark.parametrize("turn128,turn32,want", [(0.7, None, "test the quality"), (0.89, None, "test the quality"), (0.93, None, "keep oMLX"),
                                                 (1.2, None, "keep oMLX"), (0.7, 1.1, "keep oMLX")])
def test_the_outcome(tmp_path, turn128, turn32, want):
    fill(tmp_path, turn128, turn32)
    result = compare.final(tmp_path)
    assert result["outcome"] == want and result["problems"] == []
    assert result["decode"][K128]["ratio"][0] == pytest.approx(1.25) and result["decode"][K128]["word"] == "likely real"


@pytest.mark.parametrize("change", [{"correct": False}, {"error": "http_500", "finish_reason": None}, {"cache_hit_ratio": 0.5}])
def test_a_bad_start_is_never_an_outcome(tmp_path, change):
    fill(tmp_path, 0.7)
    boot(tmp_path, "splash", 1, K128, 0.7, **change)
    assert compare.final(tmp_path)["outcome"] == "incomplete"


def test_missing_data_is_incomplete(tmp_path):
    assert compare.final(tmp_path)["outcome"] == "incomplete"
    fill(tmp_path, 0.7)
    (tmp_path / f"splash-decode-{K128}-b2.jsonl").unlink()
    assert compare.final(tmp_path)["outcome"] == "incomplete"


def test_short_replies_do_not_count(tmp_path):
    fill(tmp_path, 0.7)
    for n in (1, 2):
        text(tmp_path, "splash", n, 100, tokens=50)
    assert compare.final(tmp_path)["decode"][K128] is None


def test_the_recorded_driver_is_there_and_valid():
    for context, names in compare.DRIVER_FILES.items():
        turns = [compare.stats.turn(compare.stats.read([compare.DRIVER / name]))["t_turno_s"] for name in names]
        assert len(turns) == compare.STARTS[context] and all(5.0 < t < 5.6 for t in turns)


def test_the_files(tmp_path, capsys):
    assert compare.main(["smoke", "--results", str(tmp_path)]) == 1
    for name in ("splash", "omlx"):
        boot(tmp_path, name, 0, K32)
    assert compare.main(["smoke", "--results", str(tmp_path)]) == 0
    boot(tmp_path, "omlx", 0, K32, prompt_tokens=30)
    assert compare.main(["smoke", "--results", str(tmp_path)]) == 1
    fill(tmp_path, 0.7)
    assert compare.main(["final", "--results", str(tmp_path)]) == 0
    written = (tmp_path / "comparison.md").read_text()
    assert "OUTCOME: test the quality" in written and "noise not measured" in written and "no data" not in written


def test_draft_stats(tmp_path):
    line = ("x - MTP[{}] finish=stop tokens={} cycles={} tok/cycle=2 accept={}/{} (70%) depth[d1=9/13] d0=3 {}emits[init=2] "
            "timing[backbone=100.0ms mtp=10.0ms sample=1.0ms cache=0.5ms]\n")
    (tmp_path / "omlx-speed-131072-b1-server.log").write_text(line.format(0, 40, 16, 19, 27, "") + line.format(1, 60, 24, 30, 40, "copy=1/2 in 1 ")
                                                              + line.format(2, 1, 0, 0, 0, ""))
    page = {"status": {"metrics": {"decode_output_tokens": 100, "accepted_draft_tokens": 70, "drafted_tokens": 200, "decode_wall_ms": 900.04}}}
    write(tmp_path / "splash-decode-131072-b2-status.jsonl", [{}, page])
    for smoke in ("omlx-speed-32768-b0-server.log", "splash-decode-131072-b2-server.log"):
        (tmp_path / smoke).write_text("")
    assert draft_stats.collect(tmp_path) == [
        {"engine": "omlx", "probe": "speed", "context": K128, "start": 1, "tokens": 100, "cycles": 40, "proposed": 67, "accepted": 49, "decode_ms": 223.0},
        {"engine": "splash", "probe": "decode", "context": K128, "start": 2, "tokens": 100, "cycles": 30, "proposed": 200, "accepted": 70, "decode_ms": 900.0}]
