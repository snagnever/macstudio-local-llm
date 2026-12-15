#!/usr/bin/env python3
"""Stage P (user request, 2026-12-15): oracle triage of the Longtail-SWE sample. Python 3.9 stdlib.

usage: longtail_triage.py --order results/longtail/sample-order.json [--prior FILE] [--dry-run]
  Walks each language's md5 order (longtail_sample.py) until the language's quota holds tasks that pass with the
  oracle agent. A task runs once; a failure runs a second time; two failures exclude it with the reason, and the
  next task of the same language takes its place. A language that runs out of tasks gives its missing places to
  the language with the most untried tasks left (one place at a time).
  --prior FILE  results of earlier oracle runs ({"<instance_id>": {"passed": true, "source": "..."}}): these
                tasks count as triaged and do not run again.
  Each attempt: docker pull of the task image (the wall is logged), then
    harbor run -d <DATASET_REF> -a oracle -i longtail-swe/<id> -n 1 --no-delete -y
  with the job in logs/longtail/triage/<id>-a<k>. --no-delete keeps the image for the model runs.
  Output, appended as it goes (a new start skips tasks with a final record):
    results/longtail/triage.jsonl   one line per attempt and one "final" line per task
    results/longtail/tasks-60.json  the final list (written when every quota is full) and the excluded tasks
  Stops (exit 3) when $CAMPAIGN/logs/STOP exists (the guard writes it).
"""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DATASET_REF = ("longtail-swe/longtail-swe@sha256:"
               "ae541b836c71a9140dc904ffa5fb0404698c5d39b703d3f77f62e37b1ec72a41")
DATASET_DIR = HERE / "logs/longtail/dataset/longtail-swe"
JOBS = HERE / "logs/longtail/triage"
OUT = HERE / "results/longtail"
STOP = HERE / "logs/STOP"


def image_of(iid):
    for line in (DATASET_DIR / iid / "task.toml").read_text().splitlines():
        if line.startswith("docker_image"):
            return line.split('"')[1]
    raise SystemExit(f"longtail_triage: no docker_image for {iid}")


def read_job(job):
    """(reward, exception type, Illegal instruction seen) of the one trial of a harbor job folder."""
    reward, exc, illegal = None, None, False
    for f in glob.glob(str(job / "**/result.json"), recursive=True):
        try:
            d = json.loads(Path(f).read_text())
        except (OSError, ValueError):
            continue
        if "verifier_result" not in d and "exception_info" not in d:
            continue  # the job-level result.json
        vr = d.get("verifier_result") or {}
        r = (vr.get("rewards") or {}).get("reward")
        if r is not None:
            reward = float(r)
        exc = (d.get("exception_info") or {}).get("exception_type") or exc
    for f in glob.glob(str(job / "**/verifier/test-stdout.txt"), recursive=True):
        try:
            illegal = illegal or "Illegal instruction" in Path(f).read_text(errors="replace")
        except OSError:
            pass
    return reward, exc, illegal


def reason_of(att):
    if att["pull_rc"] != 0:
        return "pull failed"
    if att["exception"]:
        return f"harbor exception {att['exception']}"
    if att["illegal_instruction"]:
        return "emulation: Illegal instruction in the tests"
    if att["reward"] is None:
        return "no verifier reward"
    return "tests fail with the gold patch"


def attempt(iid, k, log):
    img = image_of(iid)
    t0 = time.time()
    with open(JOBS / f"{iid}-a{k}-pull.log", "w") as f:
        prc = subprocess.call(["docker", "pull", "--platform", "linux/amd64", img], stdout=f, stderr=subprocess.STDOUT)
    t1 = time.time()
    job = JOBS / f"{iid}-a{k}"
    cmd = ["harbor", "run", "-d", DATASET_REF, "-a", "oracle", "-i", f"longtail-swe/{iid}", "-n", "1",
           "--no-delete", "-y", "--jobs-dir", str(JOBS), "--job-name", job.name]
    hrc = None
    if prc == 0:
        with open(JOBS / f"{iid}-a{k}-harbor.log", "w") as f:
            hrc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT)
    t2 = time.time()
    reward, exc, illegal = read_job(job) if prc == 0 else (None, None, False)
    att = {"kind": "attempt", "instance_id": iid, "attempt": k, "pull_rc": prc, "pull_s": round(t1 - t0, 1),
           "harbor_rc": hrc, "harbor_s": round(t2 - t1, 1), "reward": reward, "exception": exc,
           "illegal_instruction": illegal, "end": time.strftime("%Y-%m-%d %H:%M:%S")}
    log.write(json.dumps(att) + "\n"); log.flush()
    return att


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--order", required=True)
    ap.add_argument("--prior")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    spec = json.loads(Path(a.order).read_text())
    order, quotas = spec["order"], dict(spec["quotas"])
    prior = json.loads(Path(a.prior).read_text()) if a.prior else {}
    OUT.mkdir(parents=True, exist_ok=True); JOBS.mkdir(parents=True, exist_ok=True)
    tri = OUT / "triage.jsonl"
    final = {}
    if tri.exists():
        for line in tri.read_text().splitlines():
            d = json.loads(line)
            if d.get("kind") == "final":
                final[d["instance_id"]] = d
    lang_of = {i: l for l, ids in order.items() for i in ids}
    with open(tri, "a") as log:
        for iid, p in prior.items():
            if iid not in final:
                d = {"kind": "final", "instance_id": iid, "language": lang_of[iid], "passed": bool(p["passed"]),
                     "reason": p.get("reason"), "source": p["source"]}
                log.write(json.dumps(d) + "\n"); final[iid] = d
        log.flush()
        while True:
            passed = {l: [i for i in ids if final.get(i, {}).get("passed")] for l, ids in order.items()}
            untried = {l: [i for i in ids if i not in final] for l, ids in order.items()}
            # Move the places of an exhausted language to the language with the most untried tasks left.
            for l in sorted(quotas):
                while len(passed[l]) < quotas[l] and not untried[l]:
                    donor = max((x for x in quotas if untried[x]), key=lambda x: (len(untried[x]), x), default=None)
                    if donor is None:
                        break
                    quotas[l] -= 1; quotas[donor] += 1
                    log.write(json.dumps({"kind": "quota_move", "from": l, "to": donor}) + "\n"); log.flush()
            todo = [l for l in sorted(quotas) if len(passed[l]) < quotas[l] and untried[l]]
            if not todo:
                break
            lang = todo[0]; iid = untried[lang][0]
            if a.dry_run:
                print(f"would triage {lang} {iid}")
                final[iid] = {"passed": True}
                continue
            if STOP.exists():
                print("longtail_triage: logs/STOP exists, ending", file=sys.stderr)
                return 3
            atts = [attempt(iid, 1, log)]
            if atts[0]["reward"] != 1.0:
                if STOP.exists():
                    return 3
                atts.append(attempt(iid, 2, log))
            ok = atts[-1]["reward"] == 1.0
            d = {"kind": "final", "instance_id": iid, "language": lang, "passed": ok,
                 "reason": None if ok else " / ".join(reason_of(x) for x in atts), "source": "triage",
                 "attempts": len(atts)}
            log.write(json.dumps(d) + "\n"); log.flush(); final[iid] = d
            print(f"{time.strftime('%F %T')} {lang} {iid}: {'pass' if ok else 'FAIL ' + d['reason']}", flush=True)
    if a.dry_run:
        return 0
    chosen = [i for l, ids in order.items() for i in ids if final.get(i, {}).get("passed")
              and sum(1 for j in ids[:ids.index(i) + 1] if final.get(j, {}).get("passed")) <= quotas[l]]
    chosen.sort(key=lambda i: hashlib.md5(("42" + i).encode()).hexdigest())
    excluded = [{"instance_id": i, "language": d["language"], "reason": d["reason"]}
                for i, d in final.items() if not d.get("passed")]
    res = {"dataset": DATASET_REF, "n": len(chosen), "quotas_final": quotas,
           "tasks": [{"instance_id": i, "language": lang_of[i]} for i in chosen],
           "excluded": excluded, "excluded_languages": spec["excluded_languages"]}
    (OUT / "tasks-60.json").write_text(json.dumps(res, indent=1) + "\n")
    print(f"longtail_triage: {len(chosen)} tasks, {len(excluded)} excluded", flush=True)
    return 0 if len(chosen) == sum(spec["quotas"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
