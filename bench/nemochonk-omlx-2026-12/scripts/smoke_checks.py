#!/usr/bin/env python3
"""The checks of the "Carga" rule against a running oMLX server. Called by smoke.sh inside run-candidate.sh --exec.

Writes results/smoke-<arm>.json: {"arm", "items": {name: true|false|null}, "detail": {...}}. null means the check
could not be verified. decide.py load reads the file. Exit 0 when no item is false, 1 otherwise.

Items: health, model_type, context, reasoning_levels, needle, cached_field, cache_hit, tool_call, mtp_log,
effort_max (effort_applied when --effort is not xhigh), sampling_forced. The detail records the wall time of every request, the usage, the name of the thinking
field and the tool-call label ("ok", "no_tool_call", "invalid_json", "request_failed" or "truncated").
Runs on the rig's Python 3.9, stdlib only.

usage: smoke_checks.py --base-url URL/v1 --model ID --arm ncx --want-ctx 262144 --pack-dir DIR --out F
                       [--log FILE ...] [--mtp on|off] [--effort xhigh|high] [--timeout 3600]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pin_context import check as context_check, fetch_status  # noqa: E402

LEVELS = ["low", "high", "max"]
MAX_TOKENS = 32768  # effort max can think for thousands of tokens before the answer
NEEDLE = "amber-7391"
TOOL = {"type": "function", "function": {
    "name": "read_file", "description": "Read a file of the repository.",
    "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}
EFFORT_LOG = re.compile(r"effort\W{1,4}(\w+)", re.I)
SAMPLING_SEEDS, SAMPLING_SAME, SAMPLING_VARIED = 8, 3, 6  # of 8 answers: at most 3 distinct = same, 6 or more = varied


def judge_tool_call(message: dict) -> str:
    """"ok", "no_tool_call" (the server answered in text) or "invalid_json" (a call whose arguments do not parse)."""
    calls = message.get("tool_calls") or []
    if not calls:
        return "no_tool_call"
    for call in calls:
        args = (call.get("function") or {}).get("arguments")
        if isinstance(args, dict):
            continue
        try:
            if not isinstance(json.loads(args), dict):
                return "invalid_json"
        except (TypeError, ValueError):
            return "invalid_json"
    return "ok"


def tool_label(reply: dict) -> str:
    """judge_tool_call, after the cases that are not the model's answer: a failed request and a cut reply."""
    if reply.get("error"):
        return "request_failed"
    if reply.get("finish_reason") == "length" and not reply["message"].get("tool_calls"):
        return "truncated"
    return judge_tool_call(reply["message"])


def effort_item(efforts: set, want: str = "max") -> Optional[bool]:
    """True when the log names the wanted effort. None when it names no effort, or only one that proves nothing: xhigh
    for max (the value the probes request, which the server maps to max), low for high (the sampling check of this
    script sends low). False when it names another effort and not the wanted one."""
    if want in efforts:
        return True
    if not efforts - {"xhigh" if want == "max" else "low"}:
        return None
    return False


def cache_ratio(usage: dict) -> Optional[float]:
    """cached_tokens / prompt_tokens, or None when the server does not report cached_tokens."""
    details = usage.get("prompt_tokens_details")
    if not isinstance(details, dict) or "cached_tokens" not in details or not usage.get("prompt_tokens"):
        return None
    return round(details["cached_tokens"] / usage["prompt_tokens"], 4)


def sampling_forced(asked_greedy: list, min_p_greedy: list) -> Optional[bool]:
    """Does the server ignore temperature, top_p and top_k of a request? One answer per seed in each list.

    asked_greedy: the requests ask for temperature 0 and top_k 1. min_p_greedy: they ask for min_p 1.0, which the server
    never forces, so this control shows how much a greedy answer varies here (cache state and MTP change it a little).
    True: the first list varies and the control does not. False: the first list does not vary. None: anything else.
    Until 2026-12-24 this check compared one uncached answer with two cached ones: a server that is not repeatable
    could give False with the sampling forced.
    """
    if len(asked_greedy) < SAMPLING_SEEDS or len(min_p_greedy) < SAMPLING_SEEDS or not all(asked_greedy + min_p_greedy):
        return None
    if len(set(asked_greedy)) <= SAMPLING_SAME:
        return False
    return True if len(set(asked_greedy)) >= SAMPLING_VARIED and len(set(min_p_greedy)) <= SAMPLING_SAME else None


def haystack(tokens: int = 30000) -> str:
    """About `tokens` tokens of numbered filler (4 characters per token) with the needle in the middle."""
    lines = [f"Entry {i:05d}: the warehouse log reports nothing unusual for this slot." for i in range(tokens * 4 // 68)]
    lines.insert(len(lines) // 2, f"Entry special: the access code of the east gate is {NEEDLE}.")
    return "\n".join(lines)


def chat(base_url: str, payload: dict, timeout: int) -> dict:
    request = Request(f"{base_url.rstrip('/')}/chat/completions", data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    wall_start = time.time()
    try:
        with urlopen(request, timeout=timeout) as response:
            body = json.load(response)
        error = None
    except HTTPError as exc:
        body, error = {}, f"http_{exc.code}: {exc.read().decode('utf-8', 'replace')[:300]}"
    except OSError as exc:
        body, error = {}, f"connection: {exc}"
    message = ((body.get("choices") or [{}])[0].get("message") or {})
    usage = body.get("usage") or {}
    return {"wall_start": wall_start, "wall_end": time.time(), "error": error, "message": message, "usage": usage,
            "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "finish_reason": (body.get("choices") or [{}])[0].get("finish_reason")}


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--arm", required=True)
    ap.add_argument("--want-ctx", type=int, required=True)
    ap.add_argument("--pack-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--log", type=Path, action="append", default=[])
    ap.add_argument("--mtp", choices=("on", "off"), default="on")
    ap.add_argument("--effort", choices=("xhigh", "high"), default="xhigh")
    ap.add_argument("--timeout", type=int, default=3600)
    a = ap.parse_args(argv)
    items, detail = {}, {"wall_start": time.time(), "model": a.model}
    base = {"model": a.model, "reasoning_effort": a.effort, "max_tokens": MAX_TOKENS}

    # 1. health, without an API key
    try:
        with urlopen(a.base_url.rstrip("/").rsplit("/v1", 1)[0] + "/health", timeout=30) as response:
            detail["health"] = json.load(response)
        items["health"] = detail["health"].get("status") == "healthy"
    except (OSError, ValueError) as exc:
        items["health"], detail["health"] = False, str(exc)

    # 2. the context and the effort levels the server reports; the model type of the pack
    try:
        ok, got, levels = context_check(fetch_status(a.base_url), a.model, a.want_ctx)
        items["context"], items["reasoning_levels"] = ok, levels == LEVELS
        detail["max_context_window"], detail["reasoning_levels"] = got, levels
    except (OSError, ValueError) as exc:
        items["context"] = items["reasoning_levels"] = False
        detail["status_error"] = str(exc)
    try:
        detail["model_type"] = json.loads((a.pack_dir / "config.json").read_text(encoding="utf-8")).get("model_type")
    except (OSError, ValueError) as exc:
        detail["model_type"] = f"unreadable: {exc}"
    items["model_type"] = detail["model_type"] == "mistral_large5"

    # 3 and 6. the needle at 32K, then the same prefix again: the second request must reuse the cache
    hay = haystack()

    def ask(question: str) -> dict:
        return dict(base, messages=[{"role": "user", "content": hay + "\n\n" + question}])

    first = chat(a.base_url, ask("What is the access code of the east gate? Answer with the code only."), a.timeout)
    second = chat(a.base_url, ask("Which gate does the special entry name? Answer in one word."), a.timeout)
    ratio = cache_ratio(second["usage"])
    items["needle"] = NEEDLE in (first["message"].get("content") or "")
    items["cached_field"] = ratio is not None
    items["cache_hit"] = ratio is not None and ratio >= 0.90
    detail["needle"], detail["cache"] = first, dict(second, cache_ratio=ratio)
    detail["thinking_field"] = next((k for k in ("reasoning_content", "reasoning") if first["message"].get(k)), None)

    # 5. tool_choice "required": a tool call with valid JSON, not a text answer
    tool = chat(a.base_url, dict(base, tools=[TOOL], tool_choice="required", messages=[
        {"role": "user", "content": "Read the file README.md of the repository with the tool."}]), a.timeout)
    detail["tool_call"] = dict(tool, label=tool_label(tool))
    items["tool_call"] = detail["tool_call"]["label"] == "ok"

    # 4. the sampling of the Mistral card must win over the sampling a request sends
    short = {"model": a.model, "reasoning_effort": "low", "max_tokens": 512,
             "messages": [{"role": "user", "content": "Write one sentence about a lighthouse keeper."}]}
    chat(a.base_url, dict(short, seed=0), a.timeout)  # every answer below has the prompt in the cache

    def answers(**sampling) -> list:
        return [chat(a.base_url, dict(short, seed=seed, **sampling), a.timeout) for seed in range(1, SAMPLING_SEEDS + 1)]

    detail["sampling"] = {"asked_greedy": answers(temperature=0.0, top_p=1.0, top_k=1), "min_p_greedy": answers(min_p=1.0)}
    texts = {k: [r["message"].get("content") or "" for r in v] for k, v in detail["sampling"].items()}
    items["sampling_forced"] = sampling_forced(**texts)
    detail["sampling_distinct"] = {k: len(set(v)) for k, v in texts.items()}

    # 4. the server log: an MTP line (none with MTP off) and the effort the server applied
    log_text = ""
    for path in a.log:
        try:
            log_text += path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    has_mtp = "MTP[" in log_text
    items["mtp_log"] = (has_mtp if a.mtp == "on" else not has_mtp) if log_text else None
    efforts = sorted({m.lower() for m in EFFORT_LOG.findall(log_text)} & {"low", "high", "max", "xhigh", "medium"})
    if a.effort == "xhigh":
        items["effort_max"] = effort_item(set(efforts))
    else:
        items["effort_applied"] = effort_item(set(efforts), a.effort)
    detail["log"] = {"files": [str(p) for p in a.log], "bytes": len(log_text), "mtp_line": has_mtp, "efforts": efforts}

    detail["wall_end"] = time.time()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({"arm": a.arm, "items": items, "detail": detail}, indent=1, ensure_ascii=False) + "\n",
                     encoding="utf-8")
    for name, value in items.items():
        print(f"smoke {a.arm}: {name} = {value}")
    return 1 if any(v is False for v in items.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
