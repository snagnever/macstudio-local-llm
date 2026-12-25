import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bench2  # noqa: E402

pytestmark = pytest.mark.mac  # the grader runs each answer in sandbox-exec

PROMPT = (
    "import math\nfrom typing import List\n\n\n"
    "def double(x: int) -> int:\n    return 2 * x\n\n\n"
    "def total(xs: List[int]) -> int:\n    \"\"\"Sum of the doubled items.\"\"\"\n"
)
QUESTION = {
    "entry_point": "total",
    "prompt": PROMPT,
    "test_code": "def check(f):\n    assert f([1, 2]) == 6\n",
}


def _grade(answer):
    return bench2.grade("humaneval", QUESTION, answer, "stop")


def test_answer_may_use_the_imports_of_the_prompt():
    ok, _, reason = _grade("def total(xs):\n    return math.floor(2 * sum(xs))\n")
    assert ok and reason == "pass", reason


def test_answer_may_call_a_helper_that_the_prompt_defines():
    ok, _, reason = _grade("```python\ndef total(xs):\n    return sum(double(x) for x in xs)\n```")
    assert ok and reason == "pass", reason


def test_wrong_answer_still_fails():
    ok, _, reason = _grade("def total(xs):\n    return sum(xs)\n")
    assert not ok and reason == "fail"


def test_answer_without_the_function_still_fails():
    ok, _, reason = _grade("I cannot help with that.")
    assert not ok and reason == "fail"


def test_loader_keeps_the_prompt_for_the_grader(monkeypatch):
    import types
    row = {"entry_point": "total", "test": "", "prompt": PROMPT}
    monkeypatch.setitem(sys.modules, "datasets", types.SimpleNamespace(load_dataset=lambda *a, **k: [row]))
    assert bench2.load_humaneval_questions(1)[0]["prompt"] == PROMPT
