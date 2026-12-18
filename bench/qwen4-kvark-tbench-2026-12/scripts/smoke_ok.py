#!/usr/bin/env python3
"""Gate of a full Terminal-Bench run: the 5-task smoke of the arm ran, passed at least one task and had no error other
than an agent timeout. Run from the campaign folder.
usage: smoke_ok.py <arm>      exit 0: ok; 1: the smoke failed; 66: no smoke result
"""
import json
import sys
from pathlib import Path

path = Path("results/tbench") / f"tb21-{sys.argv[1]}-smoke.json"
if not path.is_file():
    print(f"smoke_ok: no {path}", file=sys.stderr)
    sys.exit(66)
s = json.loads(path.read_text())
ok = s["n"] == 5 and s["passed"] >= 1 and not set(s["errors"]) - {"AgentTimeoutError"}
print(f"smoke_ok: {sys.argv[1]}: {s['passed']}/{s['n']} passed, errors {s['errors']}: {'ok' if ok else 'failed'}")
sys.exit(0 if ok else 1)
