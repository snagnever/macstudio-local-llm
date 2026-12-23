import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("memory_after_load", HERE / "memory_after_load.py")
mal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mal)


def samples(*wired):
    return [{"t": 100 + 5 * i, "wired_gb": gb} for i, gb in enumerate(wired)]


def test_growth_uses_the_last_sample_before_the_first_request():
    assert mal.growth(samples(3.6, 40, 75.2, 90), 112) == 71.6


def test_growth_refuses_a_busy_start_and_an_unwired_model():
    assert mal.growth(samples(60, 75), 200) is None
    assert mal.growth(samples(3.6, 3.6, 3.5), 200) is None
    assert mal.growth(samples(3.6, 75), 102) is None


def test_collect_counts_a_run_once_across_worktrees(tmp_path):
    for tree in ("a", "b"):
        campaign = tmp_path / tree / "bench" / "c-2026-12"
        for folder in ("logs", "results"):
            (campaign / folder).mkdir(parents=True)
        (campaign / "logs" / "x-1-mem.jsonl").write_text("\n".join(map(json.dumps, samples(3.6, 75.2))) + "\nbroken")
        (campaign / "results" / "x-1.jsonl").write_text(json.dumps(
            {"wall_start": 200, "model_id": "o/m", "model_revision": "0142554c96", "runtime": "splash", "runtime_revision": "v1"}))
    assert mal.collect([tmp_path / "a", tmp_path / "b"]) == {("o/m", "0142554", "splash v1"): {"c-2026-12/x-1": 71.6}}
