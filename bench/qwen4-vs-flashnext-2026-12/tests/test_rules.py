"""Tests of rules.py: one verdict per rule of plan section 5, and None when data is missing."""
import json
from pathlib import Path

import rules
from qf_helpers import run_script

SU = rules.SUITES


def battery(passed, tokens=1000, n=50):
    return {s: {"n": n, "passed": p, "tokens": [tokens] * 5} for s, p in zip(SU, passed)}


def tool(correct, sessions=20, only=0):
    return {"fp0": {"correct": correct, "sessions": sessions, "reasoning_only": only}}


def ptbr(leaks, total=30):
    return ["texto"] * (total - leaks) + ["привет"] * leaks


def rec(pack, i, wall, done=True, tokens=1000):
    return {"pack": pack, "harness": "claude", "task": f"t{i}", "rep": 1, "wall_s": wall, "task_done": done,
            "output_tokens": tokens, "_stem": f"{pack}-claude-t{i}-r1"}


def matrix(pack, done, wall, tokens, n=56):
    return [rec(pack, i, wall, i < done, tokens) for i in range(n)]


def test_rules_leanqwen():
    d = {"matrix": matrix("q8", 52, 100, 1000) + matrix("lq", 50, 80, 840)}
    r = rules.leanqwen(d, "q8h", "lqh", gates=False)
    assert r["verdict"] is True and r["inputs"]["tolerance"] == 3
    d = {"matrix": matrix("q8", 52, 100, 1000) + matrix("lq", 50, 80, 900)}
    assert rules.leanqwen(d, "q8h", "lqh", gates=False)["verdict"] is False
    d = {"matrix": matrix("q8", 52, 100, 1000) + matrix("lq", 48, 80, 840)}  # 4 fewer done
    assert rules.leanqwen(d, "q8h", "lqh", gates=False)["verdict"] is False
    d = {"matrix": matrix("q8", 52, 100, 1000) + matrix("lq", 50, 86, 840)}  # wall 0.86
    assert rules.leanqwen(d, "q8h", "lqh", gates=False)["verdict"] is False


def test_rules_leanqwen_uses_splash_tokens_and_gates():
    base = matrix("q8", 52, 100, 1000) + matrix("lq", 50, 80, 9999)
    usage = {f"lq-claude-t{i}-r1": {"output_tokens": 800} for i in range(56)}
    d = {"matrix": base, "usage": usage}
    assert rules.leanqwen(d, gates=False)["verdict"] is True
    assert rules.leanqwen(d)["verdict"] is None  # battery and guards of lqh are missing
    d.update(battery={"q8h": battery([40, 30, 150]), "lqh": battery([30, 30, 150])},
             toolcall={"k2k": tool(19), "lqh": tool(19)}, ptbr={"k2k": ptbr(0), "lqh": ptbr(0)})
    assert rules.leanqwen(d)["verdict"] is False  # 10 questions behind in gpqa
    d["battery"]["lqh"] = battery([40, 30, 150])
    assert rules.leanqwen(d)["verdict"] is True


def test_rules_quant():
    d = {"battery": {"q8h": battery([40, 30, 150]), "q6h": battery([39, 30, 151])},
         "toolcall": {"q8h": tool(19), "q6h": tool(19)}, "ptbr": {"q8h": ptbr(1), "q6h": ptbr(1)}}
    assert rules.quant(d)["verdict"] is True
    d["battery"]["q6h"] = battery([38, 30, 150])
    r = rules.quant(d)
    assert r["verdict"] is False and r["inputs"]["q8h_minus_q6h_by_suite"]["gpqa"] == 2
    d["battery"]["q6h"] = battery([40, 30, 150])
    d["toolcall"]["q6h"] = tool(18)
    assert rules.quant(d)["verdict"] is False
    d["toolcall"]["q6h"] = tool(19)
    d["ptbr"]["q6h"] = ptbr(2)
    assert rules.quant(d)["verdict"] is False


def test_rules_effort_and_sparkle():
    d = {"battery": {"q8h": battery([40, 30, 150], tokens=790), "q8x": battery([41, 30, 150], tokens=1000),
                     "sph": battery([39, 30, 150], tokens=640)}}
    assert rules.effort(d)["verdict"] is True       # 0.79 of the tokens, 1 question behind
    assert rules.sparkle(d)["verdict"] is False     # 640/790 = 0.81 of q8h's tokens: not enough
    d["battery"]["q8h"] = battery([40, 30, 150], tokens=810)
    assert rules.effort(d)["verdict"] is False
    assert rules.sparkle(d)["verdict"] is True      # 640/810 = 0.79
    d["battery"]["q8h"] = battery([38, 30, 150], tokens=790)
    assert rules.effort(d)["verdict"] is False      # 3 questions behind q8x


def test_rules_guards():
    d = {"toolcall": {"k2k": tool(19), "q8h": tool(18)}, "ptbr": {"k2k": ptbr(0), "q8h": ptbr(0)}}
    assert rules.toolcall_guard(d, "q8h")["verdict"] is True
    d["toolcall"]["q8h"] = tool(17)
    assert rules.toolcall_guard(d, "q8h")["verdict"] is False
    d["toolcall"]["q8h"] = tool(19, only=1)
    assert rules.toolcall_guard(d, "q8h")["verdict"] is False
    d["ptbr"]["k2k"] = ptbr(1)  # 1/30 = 0.0333
    d["ptbr"]["q8h"] = ptbr(1)
    assert rules.language_guard(d, "q8h")["verdict"] is True
    d["ptbr"]["q8h"] = ptbr(2)  # 0.0667 > 0.0333 + 0.01
    assert rules.language_guard(d, "q8h")["verdict"] is False


def test_rules_has_no_probe_cap():
    assert not hasattr(rules, "probe_cap")


KEY = {"p1": {"A": "q8h", "B": "k2k", "task": "rubik"}, "p2": {"A": "k2k", "B": "q8h", "task": "horse"},
       "p3": {"A": "q8h", "B": "k2k", "task": "gear-city"}, "p4": {"A": "q8h", "B": "k2k", "task": "rafflesia"}}


def spec(claude, user=None, walls=None):
    return {"claude": claude, "user": user, "key": KEY, "walls": walls or {}, "auto": None}


def test_rules_category_win():
    walls = {"3d": {"q8h": [100, 120], "k2k": [150, 160]}}
    d = {"specialist": spec({"p1": "A", "p2": "A", "p3": "B", "p4": "A"}, walls=walls)}
    r = rules.category_win(d, "3d", "q8h")
    # p1: A is q8h, wins; p2: A is k2k, loses; p3: B is k2k, loses
    assert r["inputs"]["win_or_tie_rate"] == {"claude": round(1 / 3, 3)} and r["verdict"] is False
    d = {"specialist": spec({"p1": "A", "p2": "B", "p3": "tie"}, user={"p1": "A", "p2": "empate", "p3": "B"},
                            walls=walls)}
    r = rules.category_win(d, "3d", "q8h")
    assert r["inputs"]["win_or_tie_rate"] == {"claude": 1.0, "user": round(2 / 3, 3)} and r["verdict"] is True
    walls["3d"]["q8h"] = [200]
    assert rules.category_win(d, "3d", "q8h")["verdict"] is False  # slower than k2k
    assert rules.category_win(d, "animation", "q8h")["verdict"] is None


def test_rules_specialist():
    walls = {"3d": {"q8h": [100], "k2k": [900]}}
    d = {"specialist": spec({"p1": "A", "p2": "B", "p3": "A"}, walls=walls),
         "toolcall": {"k2k": tool(19), "q8h": tool(19)}, "ptbr": {"k2k": ptbr(0), "q8h": ptbr(0)},
         "swap": {"median": {"total_s": 600.0}}}
    r = rules.specialist(d, "3d", "q8h")
    assert r["verdict"] is True and r["inputs"]["time_saved_s"] == 800.0
    d["swap"]["median"]["total_s"] = 800.0
    assert rules.specialist(d, "3d", "q8h")["verdict"] is False
    d["swap"] = None
    assert rules.specialist(d, "3d", "q8h")["verdict"] is None


def test_rules_missing_data_is_none():
    d = {}
    for r in (rules.quant(d), rules.effort(d), rules.sparkle(d), rules.toolcall_guard(d, "q8h"),
              rules.language_guard(d, "q8h"), rules.leanqwen(d), rules.category_win(d, "3d", "q8h"),
              rules.specialist(d, "3d", "q8h"), rules.toolcall_guard(d, None)):
        assert r["verdict"] is None and "inputs" in r
    assert rules.quant({"battery": {"q8h": battery([1, 1, 1])}})["verdict"] is None


def test_rules_cli_reads_results_files(tmp_path):
    res = tmp_path / "results"

    def jsonl(path, rows):
        (res / path).parent.mkdir(parents=True, exist_ok=True)
        (res / path).write_text("".join(json.dumps(r) + "\n" for r in rows))

    for arm, ok in (("k2k", 19), ("q8h", 19)):
        rows = [{"record_type": "tool_turn", "correct": True, "finish_reason": "tool_calls", "tool_name": "x"}]
        rows += [{"record_type": "verdict", "correct": i < ok} for i in range(20)]
        jsonl(f"toolcall/{arm}-fp0-b.jsonl", rows)
        jsonl(f"ptbr/{arm}.jsonl", [{"content": "oi"}] * 3)
    jsonl("toolcall/q8h-fp1-b.jsonl", [{"record_type": "verdict", "correct": False}])  # fp1 is ignored
    jsonl("battery/t1/q8h/gpqa.jsonl", [{"correct": "True", "finish_reason": "stop", "completion_tokens": "10"}])
    (res / "chosen.json").write_text('{"arm": "q8h"}')
    out = res / "rules.json"
    r = run_script("rules.py", "--results", str(res), "--out", str(out))
    assert r.returncode == 0, r.stderr
    got = json.loads(out.read_text())
    assert got["toolcall_guard"]["verdict"] is True and got["language_guard"]["verdict"] is True
    assert got["quant"]["verdict"] is None and "probe_cap" not in got


def test_specialist_rules_accept_pack_names():
    """specialist.py names its folders and the pairs key by pack (k2, q6); the rules take the arm (k2k, q6h)."""
    key = {"p1": {"A": "q6", "B": "k2", "task": "rubik"}, "p2": {"A": "k2", "B": "q6", "task": "horse"}}
    d = {"specialist": {"claude": {"p1": "A", "p2": "B"}, "user": None, "key": key, "auto": None,
                        "walls": {"3d": {"q6": [100.0, 120.0], "k2": [200.0, 220.0]}}}}
    r = rules.category_win(d, "3d", "q6h")
    assert r["verdict"] is True
    assert r["inputs"]["win_or_tie_rate"] == {"claude": 1.0}
    assert r["inputs"]["median_wall_chosen_s"] == 110.0 and r["inputs"]["median_wall_base_s"] == 210.0
