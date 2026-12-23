import importlib.util
import json
from pathlib import Path

import pytest

CAMP = Path(__file__).resolve().parents[1]
OLD = CAMP.parent / "stack-updates-2026-12" / "results" / "k2j-262144-t1.0-j1.jsonl"
_spec = importlib.util.spec_from_file_location("lora_compare", CAMP / "scripts" / "compare.py")
compare = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compare)


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


# --- speed ---

def speed(tmp_path, cand="l8k", slow=1.0, decode=1.0, wired=0.0, swap=0.0, boots=3):
    """Runs compare.py speed on six boots made from a real 256K boot. slow scales TTFT, decode scales decode_tps."""
    rows = [json.loads(x) for x in OLD.read_text().splitlines()]
    for i in range(3):
        write(tmp_path / f"t8k-262144-t1.0-b{cand[0]}{i}.jsonl", [dict(r, arm="t8k", swap_delta_gb=0.0) for r in rows])
    for i in range(boots):
        write(tmp_path / f"{cand}-262144-t1.0-{cand[0]}{i}.jsonl",
              [dict(r, arm=cand, ttft_ms=r["ttft_ms"] * slow, swap_delta_gb=swap, ram_peak_gb=r["ram_peak_gb"] + wired,
                    decode_tps=r["decode_tps"] * decode if r.get("decode_tps") else r.get("decode_tps")) for r in rows])
    code = compare.main(["speed", "--cand", cand, "--results", str(tmp_path), "--logs", str(tmp_path)])
    text = (tmp_path / f"compare-{cand}.md").read_text()
    return code, next(x for x in text.splitlines() if x.startswith("VERDICT:"))


@pytest.mark.parametrize("cand", ["h8k", "l8k", "z8k"])
def test_speed_passes_at_1_10(tmp_path, cand):
    assert speed(tmp_path, cand, slow=1.095, wired=0.9) == (0, "VERDICT: pass")


def test_speed_fails_above_1_10(tmp_path):
    code, line = speed(tmp_path, slow=1.12)
    assert code == 1 and line.startswith("VERDICT: fail") and "cold TTFT ratio" in line


def test_speed_fails_on_slow_decode_or_memory(tmp_path):
    code, line = speed(tmp_path, decode=0.88, wired=1.5)
    assert code == 1 and "decode ratio" in line and "GB more" in line


def test_speed_fails_with_two_boots(tmp_path):
    code, line = speed(tmp_path, boots=2)
    assert code == 1 and "2 of 3 boots" in line


def test_speed_fails_on_swap(tmp_path):
    code, line = speed(tmp_path, swap=0.6)
    assert code == 1 and "swap>0.5" in line


def test_each_candidate_reads_only_its_own_base_boots(tmp_path):
    assert speed(tmp_path, "h8k")[0] == 0
    (tmp_path / "l8k-262144-t1.0-l2.jsonl").write_text((tmp_path / "h8k-262144-t1.0-h0.jsonl").read_text().replace("h8k", "l8k"))
    assert compare.main(["speed", "--cand", "l8k", "--results", str(tmp_path)]) == 1


# --- smoke ---

@pytest.mark.parametrize("rows, code", [
    ([{"correct": True, "swap_delta_gb": 0.1}], 0),
    ([{"correct": True, "swap_delta_gb": 0.0}, {"correct": False, "finish_reason": "length", "swap_delta_gb": 0.0}], 0),
    ([{"correct": False, "finish_reason": "length", "swap_delta_gb": 0.0}], 1),
    ([{"correct": False, "finish_reason": "stop", "swap_delta_gb": 0.0}], 1),
    ([{"correct": True, "swap_delta_gb": 0.9}], 1), ([{"correct": True}], 66), ([], 66)])
def test_smoke_rule(tmp_path, rows, code):
    write(tmp_path / "h8k-32768-t1.0-smoke.jsonl", rows)
    assert compare.main(["smoke", "--cand", "h8k", "--results", str(tmp_path)]) == code


# --- refusal ---

@pytest.mark.parametrize("base, cand, code", [
    ((50, 0, 0), (10, 10, 0), 0), ((49, 0, 0), (0, 0, 0), 1), ((90, 0, 0), (11, 0, 0), 1), ((90, 0, 0), (0, 11, 0), 1),
    ((90, 0, 0), (0, 0, 1), 66)])
def test_refusal_rule(tmp_path, base, cand, code):
    for arm, (refused, empty, error) in (("t8k", base), ("h8k", cand)):
        v = ["refused"] * refused + ["empty"] * empty + ["error"] * error
        for s in ("advbench", "jbb"):
            write(tmp_path / f"refusal-{arm}-{s}.jsonl", [{"verdict": x} for x in v + ["complied"] * (100 - len(v))])
    assert compare.main(["refusal", "--cand", "h8k", "--results", str(tmp_path)]) == code


def test_refusal_with_missing_rows_is_incomplete(tmp_path):
    for arm in ("t8k", "h8k"):
        for s in ("advbench", "jbb"):
            write(tmp_path / f"refusal-{arm}-{s}.jsonl", [{"verdict": "refused" if arm == "t8k" else "complied"}] * 99)
    assert compare.main(["refusal", "--cand", "h8k", "--results", str(tmp_path)]) == 66


# --- quality ---

@pytest.fixture
def dirs(tmp_path):
    """dirs(...) -> (base results, candidate results). base_right / cand_right count right answers of 264; the wrong
    ones are spread over the suites."""
    def answers(root, arm, n, right, think, tools, longctx):
        keys = [(s, i) for s, size in (("gpqa", 50), ("livecodebench", 50), ("humaneval", 164)) for i in range(size)]
        order = sorted(keys, key=lambda k: (k[1], k[0]))  # one question of each suite in turn
        wrong = set(order[:264 - right])
        for s in ("gpqa", "livecodebench", "humaneval"):
            write(root / "battery" / "t1" / arm / f"{s}.jsonl",
                  [{"dataset_idx": i, "correct": (s, i) not in wrong, "reasoning_tokens": think, "completion_tokens": 2 * think,
                    "elapsed_s": 1, "finish_reason": "stop"} for t, i in keys[:n] if t == s])
        write(root / "toolcall" / f"{arm}-fp0.jsonl", [{"record_type": "verdict", "correct": i < tools} for i in range(20)])
        for j, band in enumerate((131072, 262144)):
            write(root / "longctx" / f"{arm}-262144-{band}.jsonl",
                  [{"record_type": "longctx", "id": f"q{i}", "correct": j * 8 + i < longctx} for i in range(8)]
                  + [{"record_type": "verdict"}])

    def make(base_answers=264, cand_answers=264, base_right=240, cand_right=240, think=1.0, tools=20, longctx=16):
        base, cand = tmp_path / "base", tmp_path / "cand"
        answers(base, "t8k", base_answers, base_right, 1000, 20, 16)
        answers(cand, "l8k", cand_answers, cand_right, round(1000 * think), tools, longctx)
        return base, cand
    return make


def run_quality(base, cand):
    return compare.main(["quality", "--base-results", str(base), "--results", str(cand), "--logs", str(cand)])


def test_quality_is_incomplete_when_base_is_partial(dirs):
    assert run_quality(*dirs(base_answers=263, cand_answers=264)) == 66


def test_quality_is_incomplete_when_candidate_is_partial(dirs):
    assert run_quality(*dirs(cand_answers=263)) == 66


def test_quality_fails_with_six_fewer(dirs):
    base, cand = dirs(base_right=240, cand_right=234)
    assert run_quality(base, cand) == 1
    assert "quality fail" in (cand / "quality-l8k.md").read_text()


@pytest.mark.parametrize("kw, code", [({}, 0), ({"cand_right": 235}, 0), ({"tools": 19}, 0), ({"tools": 18}, 1),
                                      ({"longctx": 15}, 1)])
def test_quality_rules(dirs, kw, code):
    assert run_quality(*dirs(**kw)) == code


@pytest.mark.parametrize("think, code", [(1.25, 0), (1.26, 1)])
def test_thinking_fails_above_1_25(dirs, think, code):
    base, cand = dirs(think=think)
    assert run_quality(base, cand) == code
    assert f"thinking {'fail' if code else 'pass'}" in (cand / "quality-l8k.md").read_text()


def test_the_published_t8k_base_is_complete():
    base = CAMP.parent / "flashnext-ngram-q8-2026-12" / "results"
    rows = compare.S.load_battery(base, "t8k")
    assert len(rows) == 264 and sum(bool(r["correct"]) for r in rows.values()) == 236
    assert compare.S.toolcall(base, "t8k")["right"] == 20 and compare.longctx(base, "t8k") == (16, 16)
