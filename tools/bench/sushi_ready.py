#!/usr/bin/env python3
"""Wait until Sushi has loaded the model, check its settings, and send one short request.

usage: sushi_ready.py <server url> <model>     exit 0 = ready, 1 = not ready. Python 3.9 stdlib (the rig's).

Sushi lists the model while it still loads, so with_server.py sees a server that is not ready. CONTEXT and BUDGET come from the
environment, which the arm script of the campaign sets.
"""
from __future__ import annotations

import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LOAD_S = 900
REQUEST = {"messages": [{"role": "user", "content": "Reply with OK."}], "max_tokens": 1024, "temperature": 1.0, "top_p": 1.0,
           "reasoning_effort": "high"}


def call(url: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body else None
    with urlopen(Request(url, data=data, headers={"Content-Type": "application/json"}), timeout=900) as response:
        return json.load(response)


def wait(url: str, limit_s: float = LOAD_S, pause_s: float = 2) -> str | None:
    """None when the model is loaded, or the reason."""
    end, last = time.monotonic() + limit_s, "no answer"
    while time.monotonic() < end:
        try:
            last = str(call(f"{url}/health").get("status"))
            if last == "ok":
                return None
        except HTTPError as error:  # 503 while it loads, and after a load that failed
            last = error.read().decode(errors="replace")[:300]
            if '"error"' in last:
                return f"the load failed: {last}"
        except (URLError, OSError, ValueError) as error:
            last = str(error)
        time.sleep(pause_s)
    return f"not loaded after {limit_s:g} s: {last}"


def problems(row: dict, context: int, budget: float) -> list[str]:
    """The settings of the model that the server has. A field that it does not give is a problem too."""
    found = []
    for field, want in (("context_length", context), ("memory_budget_gb", budget)):
        if row.get(field) != want:
            found.append(f"{field} is {row.get(field)}, not {want}")
    return found


def main(url: str, model: str) -> int:
    reason = wait(url)
    found = [reason] if reason else []
    if not found:
        rows = [row for row in call(f"{url}/v1/models")["data"] if row.get("id") == model]
        print(json.dumps(rows))
        found = problems(rows[0] if rows else {}, int(os.environ["CONTEXT"]), float(os.environ["BUDGET"]))
    if not found and not (call(f"{url}/v1/chat/completions", {**REQUEST, "model": model}).get("usage") or {}).get("completion_tokens"):
        found = ["the first request has no completion tokens"]
    print("\n".join(found) or "ready")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
