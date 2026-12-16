"""One specialist-task session in OpenCode, then the produced file copied into results/.

usage: specialist.py --pack P (--task T | --svgbench SLUG) --rep N [--arm A] [--out D] [--logs D]
                     [--limit-s 1200] [--print] [--base-url URL --model ID]

The server comes from the environment (BASE_URL, MODEL_ID: what the run-candidate --exec sets) or from
--base-url/--model. The work directory starts empty (plus git init). The session runs through the
harness-delivery harness module: OpenCode, sandboxed. The session sends no sampling or effort of its own
choosing: the campaign runs it through sampling_proxy.py and sets HARNESS_CONTEXT=262144 and
HARNESS_MAX_OUTPUT=131072 (harness.py reads them when it builds the config); BASE_URL names the proxy.

Outputs, under --out (default results/specialist):
  <T>/<P>-r<N>/<file>      the file the task names (index.html or out.svg)
  <T>/<P>-r<N>/record.json wall_s, exit, timeout, file_ok, harness_version, model_id
For --svgbench SLUG, T is "svgbench-<SLUG>" and the SVG is also copied to
bench/harness-matrix/logs/opencode/<model>/<slug>.svg (see model_dir_name).

The task file format (tasks/<T>.md) is parsed by parse_task: `## Prompt`, `## Arquivo`, `## Rubrica`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parents[1]
BENCH = HERE.parent
sys.path.insert(0, str(BENCH / "harness-delivery-2026-11" / "scripts"))
sys.path.insert(0, str(BENCH / "harness-matrix" / "scripts" / "svgbench"))

TASKS_DIR = HERE / "tasks"
QUESTIONS = BENCH / "harness-matrix" / "scripts" / "svgbench" / "questions.json"
MATRIX_LOGS = BENCH / "harness-matrix" / "logs"
HARNESS = "opencode"
DEFAULT_LIMIT_S = 1200
SVG_FILE = "out.svg"


def parse_task(path) -> dict:
    """{"prompt": str, "file": str, "rubric": [(kind, value)]} from a task Markdown file."""
    sections: dict = {}
    current = None
    for line in Path(path).read_text().splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    prompt = "\n".join(sections.get("Prompt", [])).strip()
    file = "\n".join(sections.get("Arquivo", [])).strip()
    rubric = []
    for line in sections.get("Rubrica", []):
        line = line.strip()
        if line.startswith("- ") and ":" in line:
            kind, value = line[2:].split(":", 1)
            rubric.append((kind.strip(), value.strip()))
    return {"prompt": prompt, "file": file, "rubric": rubric}


def task_path(task: str) -> Path:
    return TASKS_DIR / f"{task}.md"


def model_dir_name(pack: str, arm: str | None = None) -> str:
    """Directory under bench/harness-matrix/logs/opencode/ for a pack: the k2 pack is the Flash-Next k2k arm."""
    if pack.startswith("k2"):
        return "qwen38-flashnext-k2k-178"
    return f"qwen4-35b-{arm or pack}-178"


def with_file_line(prompt: str, file: str) -> str:
    return f"{prompt}\n\nSave the result in a file named exactly {file} in the current working directory."


def svgbench_question(slug: str) -> dict:
    """The questions.json entry whose prompt matches the slug (same matching as svgbench_eval)."""
    questions = json.loads(QUESTIONS.read_text())
    if slug.isdigit() and int(slug) < len(questions):
        return questions[int(slug)]
    import svgbench_eval  # noqa: PLC0415 (path set above)
    index = svgbench_eval.match_question(slug, questions)
    if index is None:
        raise SystemExit(f"specialist: slug {slug!r} matches no single SVGBench question")
    return questions[index]


def svg_artifact_name(slug: str, rep: int) -> str:
    return f"{slug}.svg" if rep == 1 else f"{slug}-v{rep}.svg"


def target_from(args) -> "object":
    from harness import Target  # noqa: PLC0415
    base = args.base_url or os.environ.get("BASE_URL")
    model = args.model or os.environ.get("MODEL_ID")
    if not base or not model:
        raise SystemExit("specialist: set BASE_URL and MODEL_ID, or pass --base-url and --model")
    u = urlparse(base if "//" in base else f"http://{base}")
    return Target(u.hostname or "localhost", u.port or 80, model)


def _file_ok(path: Path, name: str, root: Path = None) -> bool:
    # The session writes this file: refuse a symlink or a path that leaves the work dir.
    if path.is_symlink():
        return False
    if root is not None:
        try:
            path.resolve().relative_to(Path(root).resolve())
        except ValueError:
            return False
    if not path.is_file() or path.stat().st_size == 0:
        return False
    if name.endswith(".svg"):
        return "<svg" in path.read_text(errors="replace")
    return True


def build(args, prompt: str, sid: str):
    """(Cmd, repo, home, target) for the session; creates the empty git work dir."""
    import harness  # noqa: PLC0415
    from run_session import work_root  # noqa: PLC0415
    target = target_from(args)
    logs = Path(args.logs)
    repo, home = work_root(logs) / sid, logs / "home" / sid
    for d in (repo, home):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    harness.prepare(HARNESS, home, target)
    cmd = harness.sandboxed(harness.command(HARNESS, prompt, repo, home, target))
    return cmd, repo, home, target


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", required=True)
    ap.add_argument("--rep", required=True, type=int)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--task")
    what.add_argument("--svgbench", metavar="SLUG")
    ap.add_argument("--arm", help="arm code for the svgbench model dir (non-k2 packs)")
    ap.add_argument("--out", type=Path, default=HERE / "results" / "specialist")
    ap.add_argument("--logs", type=Path, default=HERE / "logs")
    ap.add_argument("--limit-s", type=int, default=DEFAULT_LIMIT_S)
    ap.add_argument("--base-url")
    ap.add_argument("--model")
    ap.add_argument("--print", action="store_true", help="print the sandboxed command and exit")
    a = ap.parse_args(argv)

    if a.svgbench:
        task, file = f"svgbench-{a.svgbench}", SVG_FILE
        prompt = with_file_line(svgbench_question(a.svgbench)["prompt"], file)
    else:
        if not task_path(a.task).is_file():
            raise SystemExit(f"specialist: no task file {task_path(a.task)}")
        spec = parse_task(task_path(a.task))
        task, file = a.task, spec["file"]
        prompt = with_file_line(spec["prompt"], file)
    sid = f"{a.pack}-{task}-r{a.rep}"
    cmd, repo, home, target = build(a, prompt, sid)

    if a.print:
        print(json.dumps({"argv": cmd.argv, "cwd": str(cmd.cwd), "prompt": prompt, "file": file}))
        return 0

    import harness  # noqa: PLC0415
    from run_session import _execute  # noqa: PLC0415
    logs = Path(a.logs)
    (logs / "sessions").mkdir(parents=True, exist_ok=True)
    code, timed_out, wall = _execute(cmd, logs / "sessions" / f"{sid}.log", a.limit_s)
    dest = Path(a.out) / task / f"{a.pack}-r{a.rep}"
    dest.mkdir(parents=True, exist_ok=True)
    produced = repo / file
    ok = _file_ok(produced, file, repo)
    if ok:
        shutil.copyfile(produced, dest / file, follow_symlinks=False)
        if a.svgbench:
            mdir = MATRIX_LOGS / HARNESS / model_dir_name(a.pack, a.arm)
            mdir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(produced, mdir / svg_artifact_name(a.svgbench, a.rep), follow_symlinks=False)
    record = {"pack": a.pack, "task": task, "rep": a.rep, "wall_s": round(wall, 1), "exit": code,
              "timeout": timed_out, "file_ok": ok, "harness_version": harness.version(HARNESS),
              "model_id": target.model_id}
    (dest / "record.json").write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps(record))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
