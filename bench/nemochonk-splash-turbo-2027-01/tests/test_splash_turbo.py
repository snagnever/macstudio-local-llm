"""The arms, the queues and the rules. No model and no rig."""
import array
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import arms  # noqa: E402
import cycles  # noqa: E402
import decide  # noqa: E402
import predictions  # noqa: E402


def arm(*args, **env):
    return subprocess.run(["/bin/bash", str(SCRIPTS / "run-arm.sh"), *map(str, args)], capture_output=True, text=True, env={**os.environ, **env})


def server(name, **env):
    done = arm(name, "decode", 1, "--print", **env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["server"]


@pytest.mark.parametrize("pack,builds", [("gsq", ("p1706", "turbo", "all")), ("oq", ("base", "p1699", "turbo", "all"))])
def test_only_the_engine_differs(pack, builds):
    base = server(f"{pack}-paired")
    for build in builds:
        cand = server(f"{pack}-{build}", SPLASH_HEAD_SCREEN="0")
        assert [(b, c) for b, c in zip(base, cand) if b != c] == [(base[0], cand[0])] and len(base) == len(cand)
        assert cand[0].endswith(f"splash-v1.9.3-{build}/bin/splash")


def test_the_state_format_is_one_option():
    base, cand = server("gsq-paired"), server("gsq-paired-st16")
    at = cand.index("--state-format")
    assert cand[at + 1] == "bf16" and cand[:at] + cand[at + 2:] == base


@pytest.mark.parametrize("args", [("gsq-nope", "decode", 1), ("gsq-base", "nope", 1), ("oq-base", "decode", "x"), ("oq-base",), ("base", "decode", 1)])
def test_usage(args):
    assert arm(*args).returncode == 64


def read_queue(path):
    from queue_file import read_queue as read
    return read(path).lines


@pytest.mark.parametrize("name,lines", [("correct", 8), ("smoke", 12), ("cycles", 8), ("reading", 16)])
def test_the_queues_are_valid(name, lines):
    assert len(read_queue(SCRIPTS / f"queue-{name}.txt")) == lines


def test_the_queues_have_the_runs_that_the_rule_reads():
    text = (SCRIPTS / "queue-correct.txt").read_text() + (SCRIPTS / "queue-smoke.txt").read_text() + (SCRIPTS / "queue-reading.txt").read_text()
    for name in decide.SMOKES:
        assert f"run-arm.sh {name} smoke 1\n" in text
    for pack in arms.PACKS:
        assert f"predictions.py {pack}\n" in text
        for build in ("paired", "turbo"):
            for probe in ("turn32", "turn128"):
                assert all(f"run-arm.sh {pack}-{build} {probe} {n}\n" in text for n in decide.READ_STARTS)


def test_the_cycle_runs():
    for pack, names in arms.CYCLE_ARMS.items():
        runs = [run for n in decide.REPEATS for run in cycles.plan(pack, n)]
        assert len(runs) == 48 and all(runs.count((name, rows)) == 4 for name in names for rows in decide.ROWS)
    words = cycles.words("ROOT", "paired-st16", 2)
    assert "splash-v1.9.3-paired/" in words[0] and words[-2:] == ["--state-format", "bf16"]


# --- stage 1 ---

def logits(path, rows):
    for end, count in predictions.WINDOWS:
        Path(f"{path}-{end}.f32").write_bytes(array.array("f", [v for _ in range(count + 1) for v in rows]).tobytes())


def test_kl(tmp_path):
    p, q = [0.5, 0.25, 0.25], [0.25, 0.5, 0.25]
    logits(tmp_path / "a", [math.log(v) + 7 for v in p]), logits(tmp_path / "b", [math.log(v) - 3 for v in q])
    same = predictions.compare(tmp_path / "a", tmp_path / "a")
    other = predictions.compare(tmp_path / "a", tmp_path / "b")
    assert same["positions"] == 258 and abs(same["kl"]) < 1e-9 and same["same_first_choice"] == 1
    assert other["kl"] == pytest.approx(0.25 * math.log(2), abs=1e-6) and other["same_first_choice"] == 0


def jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def turn(path, cold=100.0, tool=1.0):
    jsonl(path, [{"scenario": s, "finish_reason": "stop", "error": None, "correct": True, "cache_hit_ratio": 0.0 if s == "cold" else 0.99,
                  "ttft_ms": 1000 * (cold if s == "cold" else tool), "decode_tps": 90} for s in ("cold", "identical", "append", "tool_turn")])


def stage1(path, kl=None, state="split"):
    for name in decide.SMOKES:
        turn(path / f"{name}-smoke-1.jsonl")
    jsonl(path / "predictions.jsonl", [{"pack": p, "arm": a, "error": None, "kl": (kl or {}).get(a, 0.001)} for p, c in decide.CHANGES.items() for a in ("noise", *c)])
    for pack in arms.PACKS:
        jsonl(path / f"{pack}-turbo-smoke-1-status.jsonl", [{"t": 1, "status": {"memory_plan": {"ane_ffn_bytes": 0}, "ane_ffn": {"state": state, "work": "mixers"}}}])


def test_the_predictions_rule(tmp_path):
    stage1(tmp_path, {"st16": 0.0021, "turbo": 0.0019})
    found = decide.correct(tmp_path, tmp_path)
    assert {c: r["passes"] for c, r in found["packs"]["gsq"]["changes"].items()} == {"p1706": True, "st16": False, "turbo": True}
    assert found["packs"]["oq"]["neural_engine_in_use"] and not found["smoke_problems"]
    stage1(tmp_path, state="off")
    (tmp_path / "oq-all-smoke-1.jsonl").unlink()
    found = decide.correct(tmp_path, tmp_path)
    assert not found["packs"]["gsq"]["neural_engine_in_use"] and found["smoke_problems"] == ["oq-all-smoke-1: no file"]


# --- stages 2 and 3 ---

def stage2(path, ratios, digests=None, jitter=0.002):
    jsonl(path / "cycles.jsonl", [{"pack": p, "arm": a, "rows": r, "repeat": n, "error": None, "digest": (digests or {}).get(a, "x"),
                                   "wall_ms": (10 + r) * ratios.get(a, 1) * (1 + jitter * (-1) ** n)} for p in arms.PACKS for a in arms.CYCLE_ARMS[p] for r in decide.ROWS for n in decide.REPEATS])


@pytest.mark.parametrize("ratios,digests,passed", [
    ({"p1706": 0.98, "p1699": 0.94}, {"p1699": "y"}, {"p1706", "p1699"}), ({"p1706": 0.995}, {}, set()),
    ({"p1706": 0.95}, {"p1706": "y"}, set()), ({"paired-st16": 0.97}, {"paired-st16": "y"}, {"st16"})])
def test_the_cycle_rule(tmp_path, ratios, digests, passed):
    stage2(tmp_path, ratios, digests)
    found = decide.cycles(tmp_path)
    assert {c for side in found["packs"].values() for c, r in side.items() if r["passes"]} == passed


def test_noise_and_a_missing_run_do_not_pass(tmp_path):
    stage2(tmp_path, {"p1706": 0.97}, jitter=0.05)
    assert not decide.cycles(tmp_path)["packs"]["gsq"]["p1706"]["passes"]
    jsonl(tmp_path / "cycles.jsonl", [])
    with pytest.raises(decide.Missing):
        decide.cycles(tmp_path)


def stage3(path, turbo):
    for pack in arms.PACKS:
        for build, cold in (("paired", 100), ("turbo", 100 * turbo[pack])):
            for probe in ("turn32", "turn128"):
                for n in decide.READ_STARTS:
                    turn(path / f"{pack}-{build}-{probe}-{n}.jsonl", cold * (1 + n / 1000))


def whole(tmp_path, ratios, turbo, kl=None):
    stage1(tmp_path, kl), stage2(tmp_path, ratios), stage3(tmp_path, turbo)
    for step in ("correct", "cycles", "reading"):
        assert decide.main([step], tmp_path, tmp_path) == 0
    return decide.main(["queue"], tmp_path, tmp_path), json.loads((tmp_path / "final-arms.json").read_text())


@pytest.mark.parametrize("ratios,turbo,kl,gsq,oq", [
    ({"p1706": 0.98, "p1699": 0.94}, {"gsq": 0.75, "oq": 0.75}, {}, "all", "all"),
    ({"paired-st16": 0.98}, {"gsq": 0.75, "oq": 0.95}, {}, "turbo-st16", None),
    ({"p1706": 0.98, "p1699": 0.94}, {"gsq": 1, "oq": 1}, {}, "p1706", "p1699"),
    ({}, {"gsq": 0.75, "oq": 0.75}, {"turbo": 0.1}, None, None)])
def test_the_final_arms(tmp_path, ratios, turbo, kl, gsq, oq):
    code, final = whole(tmp_path, ratios, turbo, kl)
    assert (final["gsq"]["candidate"], final["oq"]["candidate"]) == (gsq, oq) and code == (0 if gsq or oq else 3)
    lines = read_queue(tmp_path / "queue-final.txt")
    assert len(lines) == 16 * sum(a is not None for a in (gsq, oq))


def test_each_build_exists_in_the_arm_script():
    for pack, small in (("gsq", ("p1706", "st16", "turbo")), ("oq", ("paired", "p1699", "turbo"))):
        for mask in range(1, 8):
            name = arms.candidate(pack, {c for i, c in enumerate(small) if mask >> i & 1})
            assert server(f"{pack}-{name}") and arms.label(name)
    assert arms.candidate("oq", {"paired"}) == "paired" and arms.candidate("gsq", set()) is None


# --- stage 4 ---

def texts(path, tps, tokens=1024):
    jsonl(path, [{"record_type": "decode", "error": None, "context": c, "task": f"t{t}", "rep": rep, "completion_tokens": tokens, "decode_s": (tokens - 1) / (tps * (1 + t / 20))}
                 for c in (32768, 131072) for t in range(8) for rep in range(2)])


@pytest.mark.parametrize("write,cold,result", [(1.05, 1.0, "propose the build"), (1.0, 0.75, "propose the build"), (0.96, 0.75, "keep the reference"),
                                               (1.01, 0.95, "keep the reference")])
def test_the_verdict(tmp_path, write, cold, result):
    _, final = whole(tmp_path, {}, {"gsq": 0.75, "oq": 1})
    assert final["gsq"]["candidate"] == "turbo"
    for name, tps, first in (("gsq-paired", 100, 100), ("gsq-turbo", 100 * write, 100 * cold)):
        for n in decide.DECODE_STARTS:
            texts(tmp_path / f"{name}-decode-{n}.jsonl", tps * (1 + n / 1000))
        for n in decide.TURN_STARTS:
            turn(tmp_path / f"{name}-turn128-{n}.jsonl", first * (1 + n / 1000))
    assert decide.main(["final"], tmp_path, tmp_path) == 0
    found = json.loads((tmp_path / "comparison.json").read_text())
    assert found["gsq"]["verdict"] == result and found["oq"]["verdict"] == "no change passed"
    texts(tmp_path / "gsq-turbo-decode-3.jsonl", 100, tokens=100)
    assert decide.main(["final"], tmp_path, tmp_path) == 65


def test_the_words_of_a_run_on_the_live_page(tmp_path, monkeypatch):
    sides = {(pack, arm): arms.side(pack, arm) for pack in arms.PACKS for arm in (*arms.CYCLE_ARMS[pack], "all")}
    assert [key for key, side in sides.items() if side.get("reference")] == [("gsq", "paired"), ("oq", "base")]
    assert all(re.fullmatch(r"[A-Za-z0-9 .,:()+-]{1,80}", side[key]) for side in sides.values() for key in ("group", "name"))
    said = []
    monkeypatch.setattr(arms, "RESULTS", tmp_path), monkeypatch.setattr(arms, "LOGS", tmp_path)
    monkeypatch.setattr(cycles.splash_profile, "model_root", lambda *_: "ROOT")
    monkeypatch.setattr(cycles.splash_profile, "run", lambda *_: {"error": None, "wall_ms": 1.0, "digest": "x"})
    monkeypatch.setattr(cycles.state, "announce", lambda key, **fields: said.append((fields["done"], fields["current"])))
    assert cycles.main(["oq", "1"]) == 0 and len(said) == 13 and said[0] == (0, "Splash 1.9.3, no change, 1 rows") and said[-1] == (12, None)
    said.clear()
    assert cycles.main(["oq", "1"]) == 0 and said == [(12, None)]  # every run is there, and none starts again


def test_the_words_of_the_predictions_on_the_live_page(tmp_path, monkeypatch):
    sides = {(pack, arm): predictions.side(pack, arm) for pack, runs in predictions.RUNS.items() for arm in runs}
    assert [key for key, side in sides.items() if side.get("noise")] == [("gsq", "noise"), ("oq", "noise")]
    assert all(re.fullmatch(r"[A-Za-z0-9 .,:()+-]{1,80}", side[key]) for side in sides.values() for key in ("group", "name"))
    said = []
    monkeypatch.setattr(arms, "RESULTS", tmp_path), monkeypatch.setattr(arms, "LOGS", tmp_path)
    monkeypatch.setattr(predictions.splash_profile, "model_root", lambda *_: "ROOT")
    monkeypatch.setattr(predictions, "run", lambda *_: None), monkeypatch.setattr(predictions, "compare", lambda *_: {"kl": 0.0, "same_first_choice": 1.0})
    monkeypatch.setattr(predictions.state, "announce", lambda key, **fields: said.append((fields["done"], fields["current"], fields["plan"])))
    names = [sides["oq", arm]["name"] for arm in predictions.RUNS["oq"]]
    assert predictions.main(["oq"]) == 0 and predictions.REFERENCE_NAME not in names
    assert said == [(0, predictions.REFERENCE_NAME, names), *((i, name, names) for i, name in enumerate(names)), (3, None, names)]
    assert all(r["limit"] == 2.0 and r["name"] in names for r in map(json.loads, (tmp_path / "predictions.jsonl").read_text().splitlines()))
