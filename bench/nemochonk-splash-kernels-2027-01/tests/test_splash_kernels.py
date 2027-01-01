"""The engines, the queues and the rules. No model and no rig."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import decide  # noqa: E402
import cycle_profile  # noqa: E402

TOOLS = SCRIPTS.parents[2] / "tools/bench"


def arm(*args, **env):
    return subprocess.run(["/bin/bash", str(SCRIPTS / "run-arm.sh"), *map(str, args)], capture_output=True, text=True, env={**os.environ, **env})


def server(engine, **env):
    done = arm(engine, "decode", 1, "--print", **env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["server"]



@pytest.mark.parametrize("engine", ["paired", "floor", "both"])
def test_only_the_engine_differs(engine):
    base, cand = server("base"), server(engine, SPLASH_REASONING_EFFORT="low")
    assert [(b, c) for b, c in zip(base, cand) if b != c] == [(base[0], cand[0])] and len(base) == len(cand)
    assert cand[0].endswith(f"splash-v1.9.3-{engine}/bin/splash")


@pytest.mark.parametrize("args", [("nope", "decode", 1), ("base", "nope", 1), ("base", "decode", "x"), ("base",)])
def test_usage(args):
    assert arm(*args).returncode == 64


@pytest.mark.parametrize("name,lines", [("smoke", 9), ("profile", 1), ("texts-4", 12), ("texts-2", 6), ("texts-extra", 15)])
def test_the_queues_are_valid(name, lines):
    sys.path.insert(0, str(TOOLS))
    from queue_file import read_queue
    assert len(read_queue(SCRIPTS / f"queue-{name}.txt").lines) == lines


# --- stage 2 ---

OUTPUT = """B1 output digest 0123456789abcdef

B1: fused gpu ms in order: 20.00 22.00
B1: mean fused gpu 21.000 ms

B1: median fused gpu 22.00 ms, wall 23.00 ms, 1 command(s) per cycle, 2.50 tokens per cycle, 8.80 wall ms per token
"""


def test_the_numbers_of_a_profile():
    assert cycle_profile.read(OUTPUT) == {"gpu_ms": 21.0, "wall_ms": 22.0, "tokens_per_cycle": 2.5, "digest": "0123456789abcdef"}
    with pytest.raises(ValueError):
        cycle_profile.read("decode-profile: cannot open the model")


def test_each_side_goes_first_in_half_of_the_runs():
    runs = cycle_profile.plan()
    assert len(runs) == len(set(runs)) == 16 and sum(r[0] == "base" for r in runs[::2]) == 4


def test_the_model_folder_needs_the_pack_and_the_draft(tmp_path, monkeypatch):
    for name, draft in (("a", "/hub/other/model.safetensors"), ("b", f"/hub/{cycle_profile.DRAFT}/model.safetensors")):
        (tmp_path / name / "target").mkdir(parents=True), (tmp_path / name / "draft").mkdir()
        (tmp_path / name / "target" / cycle_profile.PACK).symlink_to("/gone.gguf")
        (tmp_path / name / "draft/model.safetensors").symlink_to(draft)
    monkeypatch.setattr(cycle_profile, "MODELS", tmp_path)
    assert cycle_profile.model_root().name == "b"


def profiles(ratio, digest="a", jitter=0.002):
    return [{"arm": a, "rows": r, "repeat": n, "error": None, "digest": digest if a == "paired" else "a",
             "wall_ms": r * 5 * (ratio if a == "paired" else 1) * (1 + jitter * (-1) ** n), "gpu_ms": r * 5} for a in ("base", "paired") for r in (4, 8) for n in range(1, 5)]


@pytest.mark.parametrize("records,verdict", [
    (profiles(0.95), "pass"), (profiles(0.985), "out"), (profiles(1.05), "out"), (profiles(0.95, digest="b"), "out"),
    (profiles(0.97, jitter=0.05), "out"), (profiles(0.95)[1:], "incomplete")])
def test_the_gate(records, verdict):
    assert decide.gate(records)["verdict"] == verdict


# --- stage 3 ---

def write(folder, engine, start, tps, tokens=1024):
    rows = [{"record_type": "decode", "error": None, "context": c, "task": f"t{t}", "rep": rep, "completion_tokens": tokens, "decode_s": (tokens - 1) / (tps * (1 + t / 20))}
            for c in decide.CONTEXTS for t in range(8) for rep in range(2)]
    (folder / f"{engine}-decode-{start}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def verdicts(tmp_path, speeds, gate="pass"):
    (tmp_path / "gate.json").write_text(json.dumps({"verdict": gate}))
    for engine, tps in speeds.items():
        for start, factor in enumerate((0.997, 1, 1.003), 1):
            write(tmp_path, engine, start, tps * factor)
    return decide.texts(tmp_path, tmp_path)


def test_the_verdict_of_each_engine(tmp_path):
    result = verdicts(tmp_path, {"base": 98, "paired": 103, "floor": 100, "both": 97})
    assert {a: r["verdict"] for a, r in result["arms"].items()} == {"paired": "propose the build", "floor": "small gain", "both": "no gain"}
    assert result["verdict"] == "paired" and "experts beside the attention" in decide.page(result)


@pytest.mark.parametrize("both,winner", [(105, "paired"), (110, "both")])
def test_one_change_wins_a_tie(tmp_path, both, winner):
    assert verdicts(tmp_path, {"base": 98, "paired": 104.5, "floor": 98, "both": both})["verdict"] == winner


def test_without_paired_only_floor_is_read(tmp_path):
    result = verdicts(tmp_path, {"base": 98, "floor": 98}, gate="out")
    assert list(result["arms"]) == ["floor"] and result["verdict"] == "keep the release"


def test_the_extra_stage_reads_its_own_starts(tmp_path):
    for engine, tps in {"base": 98, "paired": 96, "both": 103}.items():
        write(tmp_path, engine, 1, 500)  # a start of stage 3 must not count
        for start in decide.EXTRA_STARTS:
            write(tmp_path, engine, start, tps * (1 + start / 2000))
    result = decide.judge(decide.EXTRA_ARMS, decide.EXTRA_STARTS, tmp_path, tmp_path)
    assert {a: r["verdict"] for a, r in result["arms"].items()} == {"paired": "no gain", "both": "propose the build"}
    assert len(result["start_tps"]["base"]) == 5 and max(result["start_tps"]["base"]) < 200


def test_the_extra_queue_writes_the_starts_that_the_rule_reads():
    lines = [line.split()[-3::2] for line in (SCRIPTS / "queue-texts-extra.txt").read_text().splitlines() if line.startswith("extra ")]
    assert sorted(lines) == sorted([a, str(n)] for a in decide.EXTRA_ARMS for n in decide.EXTRA_STARTS)


def test_a_missing_start_and_a_short_reply_are_not_valid(tmp_path):
    verdicts(tmp_path, {"base": 98, "floor": 98}, gate="out")
    write(tmp_path, "floor", 2, 98, tokens=100)
    (tmp_path / "base-decode-3.jsonl").unlink()
    problems = decide.texts(tmp_path, tmp_path)["problems"]
    assert any("100 tokens" in p for p in problems) and "base-decode-3: no file" in problems
