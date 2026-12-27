#!/usr/bin/env python3
"""Add the decode cycles of the oMLX log to the records of ab.py. usage: omlx_cycles.py SERVER_LOG results/omlx.jsonl

oMLX writes one MTP line for each answer, with the number of cycles and the time of their parts. A line belongs to the record whose
request was open at that time. The file changes only when each record has exactly one line with its number of tokens.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

LINE = re.compile(r"^(\S+ [\d:]+,\d+) .* MTP\[\d+\] finish=\S+ tokens=(\d+) cycles=(\d+) .*timing\[(.*)\]")

lines = []
for text in Path(sys.argv[1]).read_text(errors="replace").splitlines():
    found = LINE.match(text)
    if found:
        when = datetime.strptime(found[1], "%Y-%m-%d %H:%M:%S,%f").timestamp()
        lines.append((when, int(found[2]), int(found[3]), sum(float(ms) for ms in re.findall(r"=([\d.]+)ms", found[4]))))
target = Path(sys.argv[2])
rows = [json.loads(line) for line in target.read_text().splitlines()]
for row in rows:
    mine = [line for line in lines if row["wall_start"] <= line[0] <= row["wall_end"] + .5]
    if len(mine) != 1 or abs(mine[0][1] - row["completion_tokens"]) > 1:
        sys.exit(f"block {row['block']} {row['way']}: {row['completion_tokens']} tokens, and the log has {mine}")
    row["cycles"], row["cycles_ms"] = mine[0][2], round(mine[0][3], 1)
target.write_text("".join(json.dumps(row) + "\n" for row in rows))
print(f"{len(rows)} records have their cycles")
