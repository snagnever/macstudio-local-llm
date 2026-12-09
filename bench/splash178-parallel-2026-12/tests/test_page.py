"""Section 9 of the rig card shows the numbers of results/section9.json and changes nothing else (Task 4)."""
import json
import re
import subprocess

from sp_helpers import HERE

REPO = HERE.parents[1]
PAGE = "reports/qwen38-flashnext-rig-card.html"
SECTION = re.compile(r'<section class="block" id="concurrency">.*?</section>', re.S)
JS = re.compile(r"/\* parallel sessions \*/.*?(?=\n  /\* agents \*/)", re.S)

# The values of section9.json that the cards and the charts show.
CLAUDE_CELLS = ("v178", "v150", "mlx")
CLAUDE_BLOCKS = ("alone", "pair", "subagents")
CLAUDE_METRICS = ("tps_p50", "tps_min", "ttft_p90")
WALLS = ("serial_sum_s", "pair_wall_s", "sub_wall_s")
STREAM_CELLS = ("v178", "v150")


def used_values(s9):
    out = []
    for cell in CLAUDE_CELLS:
        c = s9["claude"][cell]
        out += [(f"{cell}.{b}.{m}", c[b][m]) for b in CLAUDE_BLOCKS for m in CLAUDE_METRICS]
        out += [(f"{cell}.{w}", c[w]) for w in WALLS]
    for cell in STREAM_CELLS:
        out += [(f"{cell}.128K.{n}", s9["streams"][cell]["131072"][n]["worst_s"]) for n in "1234"]
    out.append(("v178.256K", s9["long256"]["v178"]["worst_s"]))
    return out


def parts(text):
    section, js = SECTION.search(text), JS.search(text)
    assert section and js
    return section.group(0), js.group(0)


def test_section9_numbers_in_page():
    s9 = json.loads((HERE / "results" / "section9.json").read_text())
    shown = "\n".join(parts((REPO / PAGE).read_text(encoding="utf-8")))
    missing = [(k, f"{v:.1f}") for k, v in used_values(s9) if f"{v:.1f}" not in shown]
    assert not missing


def test_only_section9_changed():
    old = subprocess.run(["git", "show", f"origin/main:{PAGE}"], cwd=REPO, capture_output=True, text=True, check=True)
    new = (REPO / PAGE).read_text(encoding="utf-8")
    blank = lambda t: JS.sub("JS", SECTION.sub("SECTION", t))  # noqa: E731
    assert blank(old.stdout) == blank(new)
