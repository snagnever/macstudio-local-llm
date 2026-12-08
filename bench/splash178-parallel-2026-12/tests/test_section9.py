import json
import shutil

import pytest
from sp_helpers import HERE

import section9

BENCH = HERE.parent


def copy(src, pattern, dst):
    dst.mkdir(parents=True, exist_ok=True)
    files = list(src.glob(pattern))
    assert files, pattern
    for f in files:
        shutil.copy(f, dst)


def test_section9_matches_published(tmp_path):
    src = BENCH / "claude-code-concurrency-2026-11" / "results"
    for cell, kinds in (("v150", ("rc1r", "rc2r", "rc2sr")), ("v177", ("rc2r", "rc2sr"))):
        for k in kinds:
            copy(src, f"*-{k}*-*.json*", tmp_path / "results" / cell)
    out = tmp_path / "section9.json"
    section9.main(["--results", str(tmp_path / "results"), "--logs", str(tmp_path / "logs"), "--out", str(out)])
    c = json.loads(out.read_text())["claude"]
    v = c["v150"]
    near = lambda x: pytest.approx(x, abs=0.1)  # noqa: E731
    assert [v[k]["tps_p50"] for k in ("alone", "pair", "subagents")] == [near(126.1), near(89.2), near(82.8)]
    assert [v[k]["tps_min"] for k in ("alone", "pair", "subagents")] == [near(78.9), near(39.0), near(20.1)]
    assert [v[k]["ttft_p90"] for k in ("alone", "pair", "subagents")] == [near(1.6), near(4.8), near(8.4)]
    assert (v["serial_sum_s"], v["pair_wall_s"], v["sub_wall_s"]) == (near(416.0), near(390.8), near(860.9))
    assert v["alone"]["tasks"] == 4 and v["pair"]["tasks"] == 6 and v["pair"]["http_errors"] == 0
    # A cell without rc1 has no sequence to compare with.
    w = c["v177"]
    assert w["alone"] is None and w["serial_sum_s"] is None and w["time_saved"] is None
    assert w["pair_wall_s"] == near(390.8)


def test_long256_matches_published_177(tmp_path):
    copy(BENCH / "stack-updates-2026-12" / "results", "k2c2LL-262144-j*-*.jsonl", tmp_path / "r" / "v177")
    long = section9.build(tmp_path / "r", tmp_path / "l")["long256"]["v177"]
    assert long["worst_s"] == pytest.approx(15.0, abs=0.05) and len(long["reps"]) == 2


def test_streams_ratio_uses_the_solo_arm_of_the_cell(tmp_path):
    src = BENCH / "splash-concurrency-2026-10" / "results"
    tag = sorted(src.glob("k2c1-131072-*-s1.jsonl"))[0].name.split("-")[2]
    for arm in ("k2c1", "k2c2a"):
        copy(src, f"{arm}-131072-{tag}-*.jsonl", tmp_path / "r" / "v150")
    for f in (tmp_path / "r" / "v150").iterdir():
        f.rename(f.with_name(f.name.replace(f"-{tag}-", "-p1-")))
    s = section9.build(tmp_path / "r", tmp_path / "l")["streams"]["v150"]["131072"]
    assert s["1"]["worst_s"] == pytest.approx(6.1, abs=0.05) and s["1"]["ratio"] == 1.0
    assert s["2"]["worst_s"] == pytest.approx(15.4, abs=0.05)
    assert s["2"]["ratio"] == pytest.approx(s["2"]["worst_s"] / s["1"]["worst_s"])
    assert s["1"]["aux_p95"] is None and s["2"]["aux_p95"] > 0 and s["2"]["needles"] > 0


def test_external_traffic(tmp_path):
    """Review Focus 3: the server log has more finished requests than the proxy saw."""
    log = ("10:00:01 Started · input 10 · cached 0 · effort xhigh · thinking on\n"
           "10:00:02 Done · input 10 · cached 0 · output 4 · TTFT 1.0s · 9.0 tok/s\n"  # 1.5.0: no request number
           "10:00:03 Done · request 2 · input 10 · cached 0 · output 4 · TTFT 1.0s · 9.0 tok/s\n"
           "10:00:04 Done · request 3 · input 10 · cached 0 · output 4 · TTFT 1.0s · 9.0 tok/s\n")
    (tmp_path / "boot.log").write_text(log)
    row = {"ttft_s": 1.0, "output_tokens": 4, "input_tokens": 10, "status": 200}
    empty = {"ttft_s": None, "output_tokens": 0, "input_tokens": 0, "status": 200}
    (tmp_path / "req.jsonl").write_text("\n".join(json.dumps(r) for r in (row, row, empty)))
    assert section9.traffic(tmp_path / "boot.log", [tmp_path / "req.jsonl"]) == (3, 2)
