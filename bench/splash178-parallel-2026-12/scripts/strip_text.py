#!/usr/bin/env python3
"""Remove the session text from results/<cell>/cc-*.json before a commit: the final answer ("result") goes, and
the denied tool calls become a count. Usage: strip_text.py results"""
import json
import sys
from pathlib import Path

for path in sorted(Path(sys.argv[1]).glob("*/**/cc-*.json")):
    data = json.loads(path.read_text(encoding="utf-8"))
    denied = data.get("permission_denials")
    if "result" in data or isinstance(denied, list):
        data.pop("result", None)
        data["permission_denials"] = len(denied) if isinstance(denied, list) else denied
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print("stripped", path)
