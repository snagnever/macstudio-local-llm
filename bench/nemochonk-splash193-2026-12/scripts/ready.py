#!/usr/bin/env python3
"""Send one short request before the measurement, because oMLX loads the weights with the first one. Then check the context.

usage: ready.py <splash|omlx> <base url> <model>. Exit 0 = ready, 1 = not ready. Python 3.9 stdlib (the rig's).
"""
from __future__ import annotations

import json
import sys
from urllib.request import Request, urlopen

CONTEXT = 262144
REQUEST = {"messages": [{"role": "user", "content": "Reply with OK."}], "max_tokens": 256, "temperature": 1.0, "top_p": 1.0,
           "top_k": 0, "min_p": 0.005, "reasoning_effort": "high"}


def call(url: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body else None
    with urlopen(Request(url, data=data, headers={"Content-Type": "application/json"}), timeout=900) as response:
        return json.load(response)


def problems(arm: str, base_url: str, model: str) -> list[str]:
    tokens = (call(f"{base_url}/chat/completions", {**REQUEST, "model": model}).get("usage") or {}).get("completion_tokens")
    found = [] if tokens else ["the first request has no completion tokens"]
    if arm == "omlx":  # its default is 32768, and it drops a wrong key of model_settings.json with no error
        models = call(f"{base_url}/models/status").get("models") or []
        windows = [m.get("max_context_window") for m in models if model in (m.get("id"), m.get("model_alias"))]
        if windows != [CONTEXT]:
            found.append(f"max_context_window is {windows}, not {CONTEXT}")
    return found


if __name__ == "__main__":
    bad = problems(*sys.argv[1:4])
    print("\n".join(bad) or "ready")
    sys.exit(1 if bad else 0)
