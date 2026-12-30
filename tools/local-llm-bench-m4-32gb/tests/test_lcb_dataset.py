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

import pytest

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


def test_a_list_of_ids_gives_these_problems_in_this_order(monkeypatch, tmp_path):
    _fake_dataset(monkeypatch, tmp_path, ["hard"] * 10)
    questions = bench2.load_livecodebench_questions(1, "release_v1", ids=["q7", "q2"])
    assert [(q["question_num"], q["question_id"], q["dataset_idx"]) for q in questions] == [(1, "q7", 7), (2, "q2", 2)]
    with pytest.raises(KeyError):
        bench2.load_livecodebench_questions(1, "release_v1", ids=["q99"])


def test_the_named_lists_are_for_the_pinned_dataset(monkeypatch):
    names = sorted(p.stem for p in bench2.LCB_LISTS.glob("lcb-*.json"))
    assert "lcb-hard-100" in names
    for name in names:
        chosen = bench2.lcb_list(name)
        assert chosen["name"] == name and chosen["about"] and len(set(chosen["ids"])) == len(chosen["ids"]) == int(name.split("-")[-1])
    monkeypatch.setattr(bench2, "LCB_REVISION", "0" * 40)
    with pytest.raises(ValueError):
        bench2.lcb_list("lcb-hard-100")


def test_the_list_of_100_is_the_draw_with_one_problem_replaced():
    chosen = bench2.lcb_list("lcb-hard-100")
    assert [(r["out"], r["in"]) for r in chosen["replaced"]] == [("abc355_e", "3531")]
    assert "3531" in chosen["ids"] and "abc355_e" not in chosen["ids"]
    assert sorted(i for ids in chosen["areas"].values() for i in ids) == sorted(chosen["ids"])  # each problem has one area


def test_the_25_harder_problems_are_not_in_the_list_of_100():
    chosen = bench2.lcb_list("lcb-hard-extra-25")
    assert not set(chosen["ids"]) & set(bench2.lcb_list("lcb-hard-100")["ids"])
    assert sorted(i for ids in chosen["areas"].values() for i in ids) == sorted(chosen["ids"])
    # Each block of 5 has the two bands of the public results, 0% and 1 to 24%, so a stop at the end of a block is fair.
    never = [chosen["public_mean"][i] == 0 for i in chosen["ids"]]
    assert [sum(never[at:at + 5]) for at in range(0, 25, 5)] == [3, 2, 3, 2, 3] and max(chosen["public_mean"].values()) < 25


def test_without_the_filter_the_sample_does_not_change(monkeypatch, tmp_path):
    _fake_dataset(monkeypatch, tmp_path, ["easy", "hard"] * 30)
    random.seed(bench2.SEED)
    expected = random.sample(range(60), 20)
    assert [q["dataset_idx"] for q in bench2.load_livecodebench_questions(20, "release_v1")] == expected
