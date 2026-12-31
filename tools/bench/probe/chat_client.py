"""One whole chat answer with its record, and the options that the quality probes share. Python 3.9 (the rig's) and no dependency."""
from __future__ import annotations

import argparse
import json
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SETTINGS = {"reasoning_effort": str, "temperature": float, "top_p": float, "top_k": int, "min_p": float}


def add_options(parser: argparse.ArgumentParser, max_tokens: int | None, timeout: float) -> None:
    for name in ("--base-url", "--model", "--arm"):
        parser.add_argument(name, required=True)
    parser.add_argument("--output", type=Path, required=True, help="JSONL file; the records are added at its end")
    parser.add_argument("--max-tokens", type=int, default=max_tokens)
    parser.add_argument("--timeout", type=float, default=timeout, help="seconds for one answer")
    for name, kind in (("--reasoning-effort", str), ("--temperature", float), ("--top-p", float), ("--top-k", int), ("--min-p", float)):
        parser.add_argument(name, type=kind, help="not sent when it is left out: the value of the server applies")


def settings(args: argparse.Namespace) -> dict:
    """The fields of the request that do not change from one prompt to the next."""
    given = {name: getattr(args, name) for name in SETTINGS}
    return {"model": args.model, "max_tokens": args.max_tokens, **{k: v for k, v in given.items() if v is not None}}


def ask(base_url: str, prompt: str, fields: dict, timeout: float) -> dict:
    """{"content", "reasoning", "record"}. A failed request does not raise: its record has the error."""
    record = {"wall_start": time.time(), "wall_end": None, "prompt_tokens": None, "completion_tokens": None, "cached_tokens": None,
              "reasoning_tokens": None, "reasoning_chars": 0, "finish_reason": None, "http_status": None, "error": None}
    out = {"content": "", "reasoning": "", "record": record}
    request = Request(f"{base_url.rstrip('/')}/chat/completions", method="POST", headers={"Content-Type": "application/json"},
                      data=json.dumps({**fields, "messages": [{"role": "user", "content": prompt}]}).encode())
    try:
        with urlopen(request, timeout=timeout) as response:
            record["http_status"] = response.status
            body = json.load(response)
        choice, usage = body["choices"][0], body.get("usage") or {}
        message = choice["message"]
        out["content"] = message.get("content") or ""
        out["reasoning"] = message.get("reasoning_content") or message.get("reasoning") or ""
        record.update(prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
                      cached_tokens=(usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
                      reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                      reasoning_chars=len(out["reasoning"]), finish_reason=choice.get("finish_reason"))
    except HTTPError as error:
        record["http_status"] = error.code
        record["error"] = f"HTTP {error.code}: {error.read()[:300].decode(errors='replace')}"
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        record["error"] = f"{type(error).__name__}: {error}"[:300]
    record["wall_end"] = time.time()
    return out


def append(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
