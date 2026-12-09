#!/usr/bin/env python3
"""Whole-repository QA: the files of prompts/repo-qa.json go into one prompt, then 10 questions with exact answers.

Files are packed in the order of the "files" list ("=== path ===" headers, paths relative to the repository root)
until the estimate of 4 characters per token (or the calibrated ratio) reaches context - max_tokens - 1024
(--context is the server context); files
that do not fit are left out from the end of the list, and the sources of the answers come first. Each question is
its own request over the same prompt prefix. Grading: the answer line (after the last "ANSWER:") has to contain
one of the accepted answers after normalization (lowercase, spaces, backticks, quotes and thousands commas dropped).

usage: repo_qa.py --base-url URL --model ID --context 393216 --out F [--max-tokens 131072]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Optional

from ptbr_probe import chat, fields

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
SPEC = HERE / "prompts" / "repo-qa.json"
CHARS_PER_TOKEN = 4.0
PROMPT_MARGIN = 1024
DEFAULT_MAX_TOKENS = 131072
INSTRUCTION = ("\n\nAnswer from the files above. Give the exact value. "
               "End your reply with one line of the form 'ANSWER: <value>'.")


def load_spec(path: Path = SPEC) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def estimate_tokens(text: str, chars_per_token: float = CHARS_PER_TOKEN) -> int:
    return int(len(text) / chars_per_token) + 1


def build_package(files: list, context: int, root: Path = REPO, chars_per_token: float = CHARS_PER_TOKEN,
                  max_tokens: int = DEFAULT_MAX_TOKENS):
    """Returns (prompt prefix, paths included)."""
    budget = int((context - max_tokens - PROMPT_MARGIN) * chars_per_token)
    parts, used, included = ["Repository files, one after the other.\n\n"], 0, []
    for rel in files:
        text = f"=== {rel} ===\n{(Path(root) / rel).read_text(encoding='utf-8', errors='replace')}\n"
        if used + len(text) > budget:
            break
        parts.append(text)
        used += len(text)
        included.append(rel)
    return "".join(parts), included


def normalize(text: str) -> str:
    text = text.lower().replace("`", "").replace("'", "").replace('"', "")
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    return re.sub(r"\s+", "", text)


def grade(question: dict, content: str) -> bool:
    tail = content.rsplit("ANSWER:", 1)[1] if "ANSWER:" in content else content[-300:]
    return any(normalize(a) in normalize(tail) for a in question["answer"])


def calibrate(base_url: str, model: str, package: str, timeout: float) -> float:
    sample = package[:60000]
    body = chat(base_url, {"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": sample}]}, timeout)
    return len(sample) / int(body["usage"]["prompt_tokens"])


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--context", type=int, default=393216)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--arm", default="")
    ap.add_argument("--spec", type=Path, default=SPEC)
    ap.add_argument("--root", type=Path, default=REPO)
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    ap.add_argument("--chars-per-token", type=float, default=None, help="skip the calibration request")
    ap.add_argument("--timeout", type=float, default=7200)
    a = ap.parse_args(argv)
    spec = load_spec(a.spec)
    package, _ = build_package(spec["files"], a.context, a.root, max_tokens=a.max_tokens)
    cpt = a.chars_per_token or calibrate(a.base_url, a.model, package, a.timeout)
    package, included = build_package(spec["files"], a.context, a.root, cpt, a.max_tokens)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with a.out.open("w", encoding="utf-8") as out:
        for q in spec["questions"]:
            payload = {"model": a.model, "max_tokens": a.max_tokens,
                       "messages": [{"role": "user", "content": package + "\n" + q["question"] + INSTRUCTION}]}
            t0, body, error = time.perf_counter(), {}, None
            try:
                body = chat(a.base_url, payload, a.timeout)
            except Exception as e:  # noqa: BLE001 - the record keeps the error
                error = f"{type(e).__name__}: {e}"
            f = fields(body)
            rec = {"record_type": "repo_qa", "arm": a.arm, "context": a.context, "id": q["id"],
                   "correct": bool(body) and grade(q, f["content"]), "files_included": len(included),
                   "chars_per_token": round(cpt, 3), "prompt_tokens": f["prompt_tokens"],
                   "cached_tokens": f["cached_tokens"], "output_tokens": f["output_tokens"],
                   "reasoning_tokens": f["reasoning_tokens"], "finish_reason": f["finish_reason"],
                   "elapsed_s": round(time.perf_counter() - t0, 2), "content_tail": f["content"][-300:],
                   "error": error}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            rows.append(rec)
        out.write(json.dumps({"record_type": "verdict", "arm": a.arm, "context": a.context, "n": len(rows),
                              "correct": sum(r["correct"] for r in rows), "files_included": len(included),
                              "files_total": len(spec["files"])}) + "\n")
    print(f"repo_qa {a.arm} @{a.context}: {sum(r['correct'] for r in rows)}/{len(rows)} "
          f"({len(included)}/{len(spec['files'])} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
