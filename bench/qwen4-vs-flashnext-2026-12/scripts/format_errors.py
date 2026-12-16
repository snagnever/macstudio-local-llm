"""Count terminus-2 command-format errors in harbor run directories.

terminus-2 asks for a JSON object in the answer text (no native tool calls). When the JSON does not parse, the
next observation starts with "Previous response had parsing errors". Read-only.
usage: format_errors.py LABEL=RUN_DIR [LABEL=RUN_DIR ...]  (a run dir holds <task>/agent/trajectory.json)
"""
import json
import re
import sys
from pathlib import Path

ERROR = re.compile(r"previous response had (parsing )?errors?", re.I)


def count(run_dir):
    steps, errors, files = 0, {}, 0
    for path in sorted(Path(run_dir).glob("*/agent/trajectory.json")):
        files += 1
        task = path.parent.parent.name.rsplit("__", 1)[0]
        for step in json.loads(path.read_text())["steps"]:
            if step.get("source") != "agent":
                continue
            steps += 1
            observation = json.dumps(step.get("observation") or "", ensure_ascii=False)[:1200]
            if ERROR.search(observation):
                errors[task] = errors.get(task, 0) + 1
    total = sum(errors.values())
    return {"trajectories": files, "agent_steps": steps, "format_errors": total,
            "rate": round(total / steps, 4) if steps else None, "tasks_with_errors": len(errors), "by_task": errors}


if __name__ == "__main__":
    print(json.dumps({label: count(path) for label, path in (a.split("=", 1) for a in sys.argv[1:])}, indent=1))
