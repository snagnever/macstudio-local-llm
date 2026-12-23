#!/usr/bin/env python3
"""Check that the oMLX server applies the context this campaign asked for.

run-omlx.sh writes max_context_window per model; the global default of oMLX is 32768, and a wrong key is dropped
without an error. This reads /v1/models/status and compares. Prints one JSON line. Exit 0 = match, 1 = no match
or no such model.

usage: pin_context.py --base-url http://127.0.0.1:8000/v1 --model ID --want 262144
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Optional
from urllib.request import urlopen


def check(status: dict, model: str, want: int) -> tuple:
    """(ok, max_context_window, reasoning_levels) of `model` in a /v1/models/status body."""
    for m in status.get("models") or []:
        if m.get("id") == model:
            got = m.get("max_context_window")
            return got == want, got, m.get("reasoning_levels")
    return False, None, None


def fetch_status(base_url: str, timeout: int = 30) -> dict:
    with urlopen(f"{base_url.rstrip('/')}/models/status", timeout=timeout) as response:
        return json.load(response)


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--want", type=int, required=True)
    a = ap.parse_args(argv)
    ok, got, levels = check(fetch_status(a.base_url), a.model, a.want)
    print(json.dumps({"model": a.model, "want": a.want, "max_context_window": got, "reasoning_levels": levels, "ok": ok}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
