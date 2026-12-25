#!/usr/bin/env python3
"""Print the queue of the given arms, for queue.sh of qwen4-vs-flashnext-2026-12 (<phase> <id> <command>).

usage: make_queue.py <arm> [<arm> ...]
  cv2 cv1 hrc   phase 0 (convert) and the stages a to g; cv2 and cv1 without stage e (refusal)
  chh cdk       the stages a to g
  nch           the control: refusal, over-refusal and Claude Code (its battery and tool calls are already measured)
  t8k           the reference of the over-refusal stage
  cv2n chhn     smoke and speed with Lightning MTP off, when only the decode rule fails
The verdicts (phase h) come last, because the refusal table also shows the control. A failed gate creates logs/STOP.
Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arms  # noqa: E402

GATE = " || { touch logs/STOP; exit 1; }"
IDLE = 'bash "$REPO/bench/flashnext-next-steps-2026-10/scripts/idle-gate.sh" --minutes 10'
CONVERTER = '"$HOME/.local/opt/qwen38/omlx-v0.8.9/bin/python" scripts/convert.py'
# ptbr_probe.py sends no effort: the default of the model is high, the effort of every arm here.
PTBR = ("mkdir -p results/ptbr && touch results/{arm}-65536-t1.0-ptbr.jsonl && bash scripts/run-arm.sh {arm} 65536 --tag ptbr "
        "--exec 'python3 \"$REPO/bench/qwen4-vs-flashnext-2026-12/scripts/ptbr_probe.py\" --base-url \"$BASE_URL\" "
        "--model \"$MODEL_ID\" --out \"$CAMPAIGN/results/ptbr/{arm}.jsonl\"'")


def speed(arm: str) -> list:
    return [("b", f"speed-32k-{arm}", f"bash scripts/run-arm.sh {arm} 32768 --repeat 2 --tag b"),
            ("b", f"gate-128k-{arm}", IDLE),
            ("b", f"speed-128k-{arm}", f"bash scripts/run-arm.sh {arm} 131072 --repeat 2 --tag b"),
            memory("b", arm)]


def memory(phase: str, arm: str) -> tuple:
    return (phase, f"memory-{phase}-{arm}", f"python3 scripts/decide.py memory {arm}{GATE}")


def smoke(arm: str) -> tuple:  # the old file is emptied first: it must not pass
    return ("a", f"smoke-{arm}", f": > results/smoke-{arm}.json; bash scripts/smoke.sh {arm}")


def lines(arm: str) -> list:
    refusal = ("e", f"refusal-{arm}", f"bash scripts/refusal.sh {arm}")
    over = ("f", f"over-refusal-{arm}", f"bash scripts/over-refusal.sh {arm}")
    claude = ("g", f"claude-code-{arm}", f"bash scripts/claude-code.sh {arm}")
    if arm == "t8k":
        return [over]
    if arm == arms.CONTROL:
        return [refusal, over, claude]
    if arm in ("cv2n", "chhn"):
        return [smoke(arm)] + speed(arm)
    a = arms.ARMS[arm]
    out = [("0", f"convert-{arm}", f"{CONVERTER} {arm}{GATE}")] if a["convert"] else []
    out += [("a", f"pack-{arm}", f"python3 scripts/check_pack.py {arm}{GATE}"), smoke(arm),
            ("a", f"load-{arm}", f"python3 scripts/decide.py load {arm}{GATE}")]
    if a["convert"]:
        out.append(("a", f"drop-source-{arm}", f"bash scripts/drop_source.sh {arm}"))
    out += speed(arm)
    out += [("c", f"longctx-{arm}", f"bash scripts/longctx-arm.sh {arm} 262144 131072 262144"),
            ("c", f"toolcall-{arm}", f"bash scripts/toolcall.sh {arm}"),
            ("c", f"ptbr-{arm}", PTBR.format(arm=arm)), memory("c", arm),
            ("d", f"battery-{arm}", f"bash scripts/battery.sh {arm}"), memory("d", arm)]
    return out + ([refusal] if a["slot"] == 3 else []) + [over, claude]


def main(argv: list) -> int:
    if not argv or len(set(argv)) != len(argv) or any(a != "t8k" and a not in arms.ARMS for a in argv):
        print(__doc__, file=sys.stderr)
        return 64
    print(f"# Queue of {' '.join(argv)}, written by scripts/make_queue.py")
    for arm in argv:
        for line in lines(arm):
            print(" ".join(line))
    for arm in argv:
        if arm not in ("t8k", arms.CONTROL, "cv2n", "chhn"):
            print(f"h final-{arm} python3 scripts/decide.py final {arm}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
