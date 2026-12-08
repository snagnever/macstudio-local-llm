import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

CAMP = Path(__file__).resolve().parents[1]
OLD = CAMP.parent / "stack-updates-2026-12" / "results"
spec = importlib.util.spec_from_file_location("memcap_compare", CAMP / "scripts" / "compare.py")
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


def dry_run(**extra):
    r = subprocess.run(["bash", str(CAMP / "scripts" / "chain-memcap.sh"), "--dry-run"], capture_output=True, text=True,
                       env=dict(os.environ, **extra))
    assert r.returncode == 0, r.stderr
    return dict(part.split("\n", 1) for part in r.stdout.split("### ")[1:])


def test_queue_order_and_limit_only_on_m_boots():
    # A limit left in the shell must not reach the control.
    boots = dry_run(FLASHNEXT_SPLASH_XARGS="--max-memory 32G")
    assert list(boots) == ["c1", "m2", "m3", "c4", "c5", "m6"]
    for tag, out in boots.items():
        assert "splash-v1.7.7/bin/splash" in out and "--max-context 262144" in out and "32G" not in out
        assert ("--max-memory 64G" in out) == tag.startswith("m")
        assert ("v1.7.7-verify-auto-mem64g" in out) == tag.startswith("m")
        assert ("--scenarios cold,identical,append,tool_turn" in out) == (tag not in ("c1", "m2"))


def fake_results(tmp_path, wired_drop=10.0, revision="v1.7.7-verify-auto-mem64g", m_boots=3):
    """Six boots made from the real 256K boot of the December campaign."""
    rows = [json.loads(x) for x in (OLD / "k2j-262144-t1.0-j1.jsonl").read_text().splitlines()]
    for i in range(3):
        (tmp_path / f"k2j-262144-t1.0-c{i}.jsonl").write_text("\n".join(map(json.dumps, rows)))
    for i in range(m_boots):
        capped = [dict(r, runtime_revision=revision, ram_peak_gb=r["ram_peak_gb"] - wired_drop) for r in rows]
        (tmp_path / f"k2j-262144-t1.0-m{i}.jsonl").write_text("\n".join(map(json.dumps, capped)))
    return ["--results-dir", str(tmp_path), "--logs-dir", str(tmp_path)]


def test_compare_passes_with_same_speed_and_less_memory(tmp_path):
    assert compare.main(fake_results(tmp_path)) == 0
    assert "VERDICT: pass" in (tmp_path / "compare.md").read_text()


def test_compare_fails_when_the_limit_saves_little(tmp_path):
    assert compare.main(fake_results(tmp_path, wired_drop=3.0)) == 1
    assert "saves 3.0 GB" in (tmp_path / "compare.md").read_text()


def test_compare_fails_with_missing_boots(tmp_path):
    assert compare.main(fake_results(tmp_path, m_boots=1)) == 1


def test_compare_refuses_a_boot_without_the_limit(tmp_path):
    with pytest.raises(SystemExit):
        compare.main(fake_results(tmp_path, revision="v1.7.7-verify-auto"))


def test_slow_turn_or_slow_cold_prompt_fails():
    base = {"t_turno_s": 6.0, "cold_ttft_s": 340.0, "wired_peak_gb": 82.0, "gates_failed": []}
    boots = {"k2j": 3, "k2j64": 3}
    for slow in ({"t_turno_s": 6.7}, {"cold_ttft_s": 380.0}):
        cand = dict(base, wired_peak_gb=72.0, **slow)
        reasons = compare.verdict({("k2j", 262144): base, ("k2j64", 262144): cand}, boots)
        assert len(reasons) == 1 and "ratio" in reasons[0]
