#!/usr/bin/env python3
"""Stage P: read the Longtail-SWE harbor jobs. Python 3.9 stdlib.

usage:
  longtail_report.py --job JOB             results/longtail/JOB.json: one record per task of logs/longtail-runs/JOB,
                                           the record of JOB-retry in place of an infrastructure failure (both kept)
  longtail_report.py --gate ARM --limit-h H
                                           after job lt-ARM-a: projects the arm's 60 tasks from the mean trial wall;
                                           exit 1 when the projection is above H hours
  longtail_report.py --final               results/longtail/longtail-swe.json: both arms on the 60 tasks, the
                                           scoreboard with and without the flagged tasks, McNemar exact, languages
Per task: reward, pass, exception, trial wall, agent and verifier time, input, cached and output tokens, steps
(agent episodes), "Illegal instruction" in the terminal output, and the commands that reach the task's source
repository on GitHub or run git against a remote (a possible look at the fix).
"""
import argparse
import glob
import json
import math
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
JOBS = HERE / "logs/longtail-runs"
OUT = HERE / "results/longtail"
DATASET_DIR = HERE / "logs/longtail/dataset/longtail-swe"
MODEL_FAILURES = {"AgentTimeoutError", "ContextLengthExceededError", "OutputLengthExceededError"}
ARMS = ("q6h", "k2k")
GIT_REMOTE = re.compile(r"\bgit\s+(fetch|pull|clone|ls-remote)\b|\bgit\s+remote\s+(update|show)\b")


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def span(d, key):
    p = d.get(key) or {}
    a, b = ts(p.get("started_at")), ts(p.get("finished_at"))
    return round((b - a).total_seconds(), 1) if a and b else None


def task_meta(iid):
    text = (DATASET_DIR / iid / "task.toml").read_text()
    md = dict(re.findall(r'^(\w+)\s*=\s*"([^"]*)"\s*$', text, re.M))
    return {"repo": md.get("repo", ""), "language": md.get("language", ""), "pr_url": md.get("pr_url", "")}


def scan(trial, repo):
    """Commands that reach the source repo or a git remote, and Illegal instruction in the terminal output."""
    hits, illegal, steps = [], False, None
    tj = trial / "agent/trajectory.json"
    if tj.exists():
        t = json.loads(tj.read_text())
        steps = sum(1 for s in t.get("steps", []) if s.get("source") == "agent")
        owner_repo = repo.lower()
        for s in t.get("steps", []):
            for tc in s.get("tool_calls") or []:
                k = str((tc.get("arguments") or {}).get("keystrokes", ""))
                kl = k.lower()
                if (owner_repo and owner_repo in kl and ("github" in kl or "http" in kl)) or GIT_REMOTE.search(kl):
                    hits.append(k.strip()[:300])
            for r in ((s.get("observation") or {}).get("results") or []):
                if "Illegal instruction" in str(r.get("content", "")):
                    illegal = True
    pane = trial / "agent/terminus_2.pane"
    if pane.exists() and "Illegal instruction" in pane.read_text(errors="replace"):
        illegal = True
    return hits, illegal, steps


def trial_record(f):
    d = json.loads(Path(f).read_text())
    trial = Path(f).parent
    iid = d["task_name"].split("/")[-1]
    meta = task_meta(iid)
    ar = d.get("agent_result") or {}
    reward = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    exc = (d.get("exception_info") or {}).get("exception_type")
    hits, illegal, steps = scan(trial, meta["repo"])
    a, b = ts(d.get("started_at")), ts(d.get("finished_at"))
    return {"instance_id": iid, "language": meta["language"], "trial": trial.name, "reward": reward,
            "passed": reward is not None and float(reward) >= 1.0, "exception": exc,
            "infra_failure": bool(exc) and exc not in MODEL_FAILURES, "timeout": exc == "AgentTimeoutError",
            "wall_s": round((b - a).total_seconds(), 1) if a and b else None,
            "agent_s": span(d, "agent_execution"), "verifier_s": span(d, "verifier"),
            "env_setup_s": span(d, "environment_setup"),
            "input_tokens": ar.get("n_input_tokens"), "cached_tokens": ar.get("n_cache_tokens"),
            "output_tokens": ar.get("n_output_tokens"),
            "steps": ((ar.get("metadata") or {}).get("n_episodes")) or steps,
            "illegal_instruction": illegal, "remote_access": hits, "finished_at": d.get("finished_at")}


def read_job(job):
    recs = {}
    for f in sorted(glob.glob(str(JOBS / job / "*/result.json"))):
        r = trial_record(f)
        recs[r["instance_id"]] = r
    return recs


def job_report(job):
    first = read_job(job)
    retry = read_job(job + "-retry") if (JOBS / (job + "-retry")).exists() else {}
    tasks = []
    for iid, r in sorted(first.items()):
        if iid in retry and r["infra_failure"]:
            rr = dict(retry[iid]); rr["first_attempt"] = r; rr["retried"] = True
            tasks.append(rr)
        else:
            tasks.append(dict(r, retried=False))
    res = {"job": job, "n": len(tasks), "passed": sum(t["passed"] for t in tasks), "tasks": tasks}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{job}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(f"{job}: {res['passed']}/{res['n']} passed, {sum(t['timeout'] for t in tasks)} timeouts, "
          f"{sum(t['retried'] for t in tasks)} retried")
    return res


def gate(arm, limit_h):
    res = job_report(f"lt-{arm}-a")
    walls = [t["wall_s"] for t in res["tasks"] if t["wall_s"]]
    if not walls:
        print("gate: no trial wall"); return 1
    proj_h = statistics.mean(walls) * 60 / 3600
    out = {"arm": arm, "n": len(walls), "mean_wall_s": round(statistics.mean(walls), 1),
           "median_wall_s": round(statistics.median(walls), 1), "projected_60_h": round(proj_h, 1), "limit_h": limit_h}
    (OUT / f"gate-{arm}.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))
    return 0 if proj_h <= limit_h else 1


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value on the discordant pairs b, c (binomial, p = 0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def final():
    tl = json.loads((OUT / "tasks-60.json").read_text())
    ids = [t["instance_id"] for t in tl["tasks"]]
    arms = {}
    for arm in ARMS:
        recs = {}
        for part in ("a", "b"):
            p = OUT / f"lt-{arm}-{part}.json"
            if p.exists():
                for t in json.loads(p.read_text())["tasks"]:
                    recs[t["instance_id"]] = t
        arms[arm] = recs
    rows = []
    for iid in ids:
        a, b = arms["q6h"].get(iid), arms["k2k"].get(iid)
        flagged = bool((a and a["remote_access"]) or (b and b["remote_access"]))
        rows.append({"instance_id": iid, "language": task_meta(iid)["language"], "flagged": flagged,
                     "q6h": a, "k2k": b})

    def board(sel):
        s = {}
        for arm in ARMS:
            got = [r[arm] for r in sel if r[arm]]
            walls = [t["wall_s"] for t in got if t["wall_s"]]
            s[arm] = {"n": len(got), "passed": sum(t["passed"] for t in got),
                      "timeouts": sum(t["timeout"] for t in got),
                      "infra_failures_left": sum(t["infra_failure"] for t in got),
                      "wall_median_s": round(statistics.median(walls), 1) if walls else None,
                      "wall_total_h": round(sum(walls) / 3600, 2),
                      "output_tokens_total": sum(t["output_tokens"] or 0 for t in got),
                      "output_tokens_median": statistics.median([t["output_tokens"] or 0 for t in got]) if got else None,
                      "steps_median": statistics.median([t["steps"] or 0 for t in got]) if got else None,
                      "illegal_instruction": sum(t["illegal_instruction"] for t in got)}
        both = [r for r in sel if r["q6h"] and r["k2k"]]
        only_q6 = [r["instance_id"] for r in both if r["q6h"]["passed"] and not r["k2k"]["passed"]]
        only_k2 = [r["instance_id"] for r in both if r["k2k"]["passed"] and not r["q6h"]["passed"]]
        s["paired_n"] = len(both)
        s["only_q6h"], s["only_k2k"] = only_q6, only_k2
        s["mcnemar_exact_p"] = round(mcnemar_exact(len(only_q6), len(only_k2)), 4)
        return s

    langs = {}
    for r in rows:
        L = langs.setdefault(r["language"], {"n": 0, "q6h": 0, "k2k": 0})
        L["n"] += 1
        for arm in ARMS:
            L[arm] += bool(r[arm] and r[arm]["passed"])
    res = {"dataset": tl["dataset"], "n_tasks": len(ids), "all": board(rows),
           "without_flagged": board([r for r in rows if not r["flagged"]]),
           "flagged": [r["instance_id"] for r in rows if r["flagged"]], "languages": langs, "tasks": rows}
    (OUT / "longtail-swe.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("all", "without_flagged", "flagged")}, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--job")
    g.add_argument("--gate", choices=ARMS)
    g.add_argument("--final", action="store_true")
    ap.add_argument("--limit-h", type=float)
    a = ap.parse_args(argv)
    if a.job:
        job_report(a.job); return 0
    if a.gate:
        if a.limit_h is None:
            ap.error("--gate needs --limit-h")
        return gate(a.gate, a.limit_h)
    return final()


if __name__ == "__main__":
    sys.exit(main())
