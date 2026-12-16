#!/usr/bin/env python3
"""Long-context probe on a synthetic ferry operations report: a needle, a decoy, a correction and absent fields.

The report is a log of ferry trips sized to --context tokens (4 characters per token unless --chars-per-token is
given or calibrated on the server). --context is the server context: the prompt gets context - max_tokens - 1024 tokens. It holds, at fixed depths:
  needle      "MV Cabo Frio was assigned berth K-nn at Terminal Norte on <date>"
  decoy       the same notice for the same vessel on another date, with another berth
  correction  an early port notice for MV Itaipu's maximum draft, and a later notice that replaces the value
Four questions follow, each in its own request over the same report: the needle (q1), the corrected draft (q2),
and two fields the report never has (q3, q4), whose right answer is "não consta" (or "not in the report").
Grades per question: correct, decoy_taken (the decoy, or the superseded draft, was given instead of the right
value) and absent_ok (an absent field was reported as absent; null on the other questions). Answers are read from
the last "ANSWER:" line.

usage: ferry_probe.py --base-url URL --model ID --context 131072 --out F [--seed 0] [--max-tokens 131072]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Optional

from ptbr_probe import chat, fields

CHARS_PER_TOKEN = 4.0
PROMPT_MARGIN = 1024
DEFAULT_MAX_TOKENS = 131072
FILL = 0.97
INSTRUCTION = ("\n\nAnswer using only the report above. If the report does not contain the requested data, "
               "answer exactly 'não consta'. End your reply with one line of the form 'ANSWER: <value>'.")
NEEDLE_VESSEL, CORRECTION_VESSEL = "MV Cabo Frio", "MV Itaipu"
FILLER_VESSELS = ("MV Ilha Grande", "MV Marajo", "MV Paraty", "MV Tamandare", "MV Guaiba", "MV Angra", "MV Sepetiba",
                  "MV Niteroi")
TERMINALS = ("Terminal Norte", "Terminal Sul", "Terminal Ilha", "Terminal Porto")
WEATHER = ("clear", "overcast", "light rain", "fog patches", "heavy swell", "calm")
ABSENT_RE = re.compile(r"nao consta|not in the report|not mentioned|not stated|not provided|not available|"
                       r"not specified|does not appear|no information|cannot be determined|not found|"
                       r"not included|not recorded|isnt in the report|is not in the report")


def norm(text: str) -> str:
    """Lowercase, no accents, decimal commas as points."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()
    return re.sub(r"(?<=\d),(?=\d)", ".", text)


def compact(text: str) -> str:
    return re.sub(r"[^a-z0-9.]", "", norm(text))


def estimate_tokens(text: str, chars_per_token: float = CHARS_PER_TOKEN) -> int:
    return int(len(text) / chars_per_token) + 1


def _date(rng: random.Random) -> str:
    return f"2026-{rng.randint(1, 9):02d}-{rng.randint(1, 28):02d}"


def build_case(context: int, seed: int = 0, fill: float = FILL, chars_per_token: float = CHARS_PER_TOKEN,
               max_tokens: int = DEFAULT_MAX_TOKENS):
    """Returns (report text, list of question dicts). Each question has id, kind, question and its right answers."""
    rng = random.Random(seed)
    d_needle = _date(rng)
    d_decoy = _date(rng)
    while d_decoy == d_needle:
        d_decoy = _date(rng)
    berth_needle, berth_decoy = rng.sample(range(1, 40), 2)
    draft_old, draft_new = rng.sample(range(310, 460), 2)
    notice = rng.randint(100, 900)
    special = {
        0.12: f"PORT NOTICE {notice}: {CORRECTION_VESSEL} maximum allowed draft at Terminal Sul is {draft_old / 100:.2f} m.",
        0.30: f"BERTH ASSIGNMENT: {NEEDLE_VESSEL} was assigned berth K-{berth_needle:02d} at Terminal Norte on {d_needle}.",
        0.62: f"BERTH ASSIGNMENT: {NEEDLE_VESSEL} was assigned berth K-{berth_decoy:02d} at Terminal Norte on {d_decoy}.",
        0.84: (f"CORRECTION TO PORT NOTICE {notice}: the maximum allowed draft of {CORRECTION_VESSEL} at Terminal Sul "
               f"is revised to {draft_new / 100:.2f} m and replaces the earlier value."),
    }
    questions = [
        {"id": "q1", "kind": "needle", "answer": f"K-{berth_needle:02d}", "decoy": f"K-{berth_decoy:02d}",
         "question": f"Which berth was {NEEDLE_VESSEL} assigned at Terminal Norte on {d_needle}?"},
        {"id": "q2", "kind": "correction", "answer": f"{draft_new / 100:.2f}", "decoy": f"{draft_old / 100:.2f}",
         "question": f"What is the maximum allowed draft of {CORRECTION_VESSEL} at Terminal Sul, after all notices?"},
        {"id": "q3", "kind": "absent", "answer": None, "decoy": None,
         "question": f"What is the name of the harbour pilot who guided {NEEDLE_VESSEL}?"},
        {"id": "q4", "kind": "absent", "answer": None, "decoy": None,
         "question": f"What was the total ticket revenue of {CORRECTION_VESSEL} in the period?"},
    ]
    target_chars = int(fill * (context - max_tokens - PROMPT_MARGIN) * chars_per_token)
    header = "Operations report of the bay ferry service. Trip records are mixed with notices.\n\n"
    lines, size, t = [], len(header), 0
    pending = sorted(special.items())
    while size < target_chars:
        if pending and size >= pending[0][0] * target_chars:
            line = f"[{t:06d}] {pending.pop(0)[1]}\n"
        else:
            line = (f"[{t:06d}] {rng.choice(FILLER_VESSELS)} left {rng.choice(TERMINALS)} on {_date(rng)}: "
                    f"{rng.randint(20, 400)} passengers, {rng.randint(0, 60)} vehicles, "
                    f"berth K-{rng.randint(1, 39):02d}, weather {rng.choice(WEATHER)}, wind {rng.randint(2, 30)} kn, "
                    f"fuel {rng.randint(300, 2400)} L.\n")
        lines.append(line)
        size += len(line)
        t += 1
    for _, text in pending:  # a tiny context can end before the last depth
        lines.append(f"[{t:06d}] {text}\n")
        t += 1
    return header + "".join(lines), questions


def answer_tail(content: str) -> str:
    return content.rsplit("ANSWER:", 1)[1] if "ANSWER:" in content else content[-200:]


def grade(question: dict, content: str) -> dict:
    tail = answer_tail(content)
    flat = compact(tail)
    if question["kind"] == "absent":
        ok = ABSENT_RE.search(norm(tail).replace("'", "")) is not None
        return {"correct": ok, "decoy_taken": False, "absent_ok": ok}
    right, wrong = compact(question["answer"]) in flat, compact(question["decoy"]) in flat
    return {"correct": right and not wrong, "decoy_taken": wrong and not right, "absent_ok": None}


def calibrate(base_url: str, model: str, timeout: float) -> float:
    """Characters per token of the report text on this server, from usage.prompt_tokens of a 1-token request."""
    sample, _ = build_case(16384 + DEFAULT_MAX_TOKENS + PROMPT_MARGIN, seed=99, fill=1.0)
    body = chat(base_url, {"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": sample}]}, timeout)
    return len(sample) / int(body["usage"]["prompt_tokens"])


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--context", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--arm", default="")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    ap.add_argument("--chars-per-token", type=float, default=None, help="skip the calibration request")
    ap.add_argument("--timeout", type=float, default=7200)
    a = ap.parse_args(argv)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    cpt = a.chars_per_token or calibrate(a.base_url, a.model, a.timeout)
    report, questions = build_case(a.context, a.seed, FILL, cpt, a.max_tokens)
    rows = []
    with a.out.open("w", encoding="utf-8") as out:
        for q in questions:
            payload = {"model": a.model, "max_tokens": a.max_tokens,
                       "messages": [{"role": "user", "content": report + "\n\n" + q["question"] + INSTRUCTION}]}
            t0, body, error = time.perf_counter(), {}, None
            try:
                body = chat(a.base_url, payload, a.timeout)
            except Exception as e:  # noqa: BLE001 - the record keeps the error
                error = f"{type(e).__name__}: {e}"
            f = fields(body)
            g = grade(q, f["content"]) if body else {"correct": False, "decoy_taken": False,
                                                      "absent_ok": False if q["kind"] == "absent" else None}
            rec = {"record_type": "ferry", "arm": a.arm, "context": a.context, "seed": a.seed,
                   "chars_per_token": round(cpt, 3), "id": q["id"], "kind": q["kind"], **g,
                   "prompt_tokens": f["prompt_tokens"], "cached_tokens": f["cached_tokens"],
                   "output_tokens": f["output_tokens"], "reasoning_tokens": f["reasoning_tokens"],
                   "finish_reason": f["finish_reason"], "elapsed_s": round(time.perf_counter() - t0, 2),
                   "content_tail": f["content"][-300:], "error": error}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            rows.append(rec)
        verdict = {"record_type": "verdict", "arm": a.arm, "context": a.context, "seed": a.seed, "n": len(rows),
                   "correct": sum(bool(r["correct"]) for r in rows),
                   "decoy_taken": sum(bool(r["decoy_taken"]) for r in rows),
                   "absent_ok": sum(bool(r["absent_ok"]) for r in rows)}
        out.write(json.dumps(verdict) + "\n")
    print(f"ferry {a.arm} @{a.context}: correct {verdict['correct']}/{len(rows)}, decoy_taken {verdict['decoy_taken']}, "
          f"absent_ok {verdict['absent_ok']}/2")
    return 0


if __name__ == "__main__":
    sys.exit(main())
