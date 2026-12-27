import base64
import json
import os
import pickle
import random
import re
import sys
import types
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bench2  # noqa: E402

TESTS = [{"input": "1\n", "output": "1\n", "testtype": "stdin"}]


def _packed(obj):
    """The private-test encoding of the dataset: base64 of zlib of a pickle."""
    return base64.b64encode(zlib.compress(pickle.dumps(obj))).decode()


class _RunsOnLoad:
    """A pickle of this object calls os.mkdir when a plain pickle.loads reads it."""

    def __init__(self, target):
        self.target = target

    def __reduce__(self):
        return (os.mkdir, (self.target,))


def test_private_tests_decode_a_pickled_json_string():
    assert bench2._decode_lcb_private_tests(_packed(json.dumps(TESTS))) == TESTS


def test_private_tests_do_not_run_code_from_the_pickle(tmp_path):
    marker = tmp_path / "ran"
    assert bench2._decode_lcb_private_tests(_packed(_RunsOnLoad(str(marker)))) == []
    assert not marker.exists()


def test_loader_downloads_a_pinned_commit_of_the_dataset(monkeypatch, tmp_path):
    shard = tmp_path / "test.jsonl"
    shard.write_text(json.dumps({
        "question_id": "q1", "question_content": "Echo the input.",
        "public_test_cases": json.dumps(TESTS), "private_test_cases": "",
    }) + "\n")
    revisions = []

    def fake_download(**kwargs):
        revisions.append(kwargs.get("revision"))
        return str(shard)

    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(hf_hub_download=fake_download))
    questions = bench2.load_livecodebench_questions(1, "release_v2")

    assert [q["question_id"] for q in questions] == ["q1"]
    assert len(revisions) == 2
    assert all(re.fullmatch(r"[0-9a-f]{40}", str(r)) for r in revisions), revisions


def _fake_dataset(monkeypatch, tmp_path, rows):
    shard = tmp_path / "test.jsonl"
    shard.write_text("".join(json.dumps({"question_id": f"q{i}", "question_content": "Echo.", "difficulty": level,
                                         "public_test_cases": json.dumps(TESTS)}) + "\n" for i, level in enumerate(rows)))
    monkeypatch.setitem(sys.modules, "huggingface_hub", types.SimpleNamespace(hf_hub_download=lambda **_: str(shard)))


def test_the_difficulty_filter_keeps_one_level_and_the_index_of_the_full_dataset(monkeypatch, tmp_path):
    _fake_dataset(monkeypatch, tmp_path, ["easy", "hard", "medium", "hard"] * 5)
    questions = bench2.load_livecodebench_questions(100, "release_v1", difficulty="hard")
    assert len(questions) == 10 and {q["difficulty"] for q in questions} == {"hard"}
    assert all(q["question_id"] == f"q{q['dataset_idx']}" for q in questions)
    assert [q["question_num"] for q in questions] == list(range(1, 11))


def test_without_the_filter_the_sample_does_not_change(monkeypatch, tmp_path):
    _fake_dataset(monkeypatch, tmp_path, ["easy", "hard"] * 30)
    random.seed(bench2.SEED)
    expected = random.sample(range(60), 20)
    assert [q["dataset_idx"] for q in bench2.load_livecodebench_questions(20, "release_v1")] == expected
