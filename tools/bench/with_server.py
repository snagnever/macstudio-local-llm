#!/usr/bin/env python3
"""Start one model server, run one command against it, and stop it. Python 3.9 (the rig's) and no dependency.

usage: with_server.py --campaign DIR --name NAME --port N --run COMMAND [options] -- SERVER COMMAND...

  --campaign DIR        the folder of the campaign. Results go to DIR/results/, logs to DIR/logs/
  --name NAME           names the files of this run: letters, digits, dot, underscore and hyphen
  --port N              the port of the server command
  --run COMMAND         a shell command, run in DIR when the server is ready. Its exit code is the exit code of this script
  --ready-check COMMAND a shell command that must pass before --run, for example a check of the context (exit 70)
  --model-id ID         the served model to use, when the server has more than one
  --expect-version V    refuse to start when "<first word of the server command> --version" gives another version
  --status-path PATH    save this page of the server every 5 s in logs/NAME-status.jsonl, for example /status
  --parts N             how many parts the command has, for example 20 sessions. The run index shows it (state.py)
  --sensors             save the GPU temperature, power and use, the power of the Mac and the speed of the SSD, every 5 s in logs/NAME-sensors.jsonl. Off by default: it runs
                        macmon during the measurement, and nobody measured its cost yet
  --live-text           the live page shows the text of each answer while the model writes it: bench2.py then asks for streamed
                        answers and writes their text to logs/NAME-text.jsonl. Off by default: README.md says what it costs
  --min-free-gb N       free memory to wait for before the start (default 82, up to 2 min)
  --ready-timeout S     time for the server to load (default 900: the first start of a new Splash prepares its cache)
  --print               show the plan as JSON and start nothing

--run and --ready-check get BASE_URL (http://127.0.0.1:N/v1), SERVER_URL, MODEL_ID, NAME, OUT (results/NAME.jsonl), RESULTS
and LOGS in the environment, and BENCH_STATE and BENCH_STEP for state.py. A command that writes its records to OUT gets the memory peak and
the swap growth in each one, and the energy of the whole Mac (energy.py) in each one that has wall_start and wall_end. A record that an
earlier start of the same NAME made gets the memory of that start, or null when the system killed that start.

Files: results/runs.jsonl    one line per run: commands, commit of the tools, times, memory, exit codes
       logs/NAME-server.log  output of the server
       logs/NAME-mem.jsonl   a memory sample every 5 s, the first one before the server starts
       logs/NAME-text.jsonl  the text of the answers, only with --live-text (probe/live_text.py)
       logs/state.json       the run index: the stage of this run and the files above. In a queue this run fills the step of
                             the queue; without a queue it makes a step of its own. A failure of the index changes nothing
An older OUT of the same name moves to logs/ and is not mixed with the new one. The older memory samples move to
logs/NAME-mem.before-<time>.jsonl.

Exit codes of this script: 64 usage, 65 wrong engine version, 69 another model server runs or this one did not start,
70 ready check failed, 75 not enough free memory, 130 or 143 stopped by a signal.
The server ends on every exit. This script never stops a process that it did not start.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterator

import energy
import recordings
import rig_state
import state
from state import State

REPO = Path(__file__).resolve().parents[2]
SAMPLE_S = 5.0
MEMORY_WAIT_S = 120.0
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
_hold = {"on": False, "signal": None}  # see hold_signals()


class Stop(Exception):
    """End the run with this exit code."""

    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def log(text: str) -> None:
    print(f">>> {time.strftime('%F %T')} {text}", flush=True)


def ignore_signals() -> None:
    """From here on, a stop signal does nothing. It is a function and not SIG_IGN, which the commands that we start inherit."""
    for number in STOP_SIGNALS:
        signal.signal(number, lambda *_: None)


def exit_on_signal() -> None:
    """The first stop signal raises SystemExit(128 + number). The next ones do nothing, so they cannot interrupt the cleanup."""
    def end(number, _frame):
        if _hold["on"]:
            _hold["signal"] = _hold["signal"] or number
            return
        ignore_signals()
        raise SystemExit(128 + number)

    for number in STOP_SIGNALS:
        signal.signal(number, end)


@contextmanager
def hold_signals() -> Iterator[None]:
    """A stop signal in this block raises at its end. Else a signal during Popen() leaves a process that nobody knows. The
    mask of the system is no alternative: the new process inherits it."""
    _hold.update(on=True, signal=None)
    try:
        yield
    finally:
        _hold["on"] = False
        if _hold["signal"]:
            ignore_signals()
            raise SystemExit(128 + _hold["signal"])


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True).stdout.strip()


def process_tree(root: int) -> dict[int, int]:
    """{pid: resident kB} of a process and its descendants, and of every process in its group. A parent is before its children."""
    children: dict[int, list[int]] = {}
    size, group, parent = {}, {}, {}
    for line in subprocess.run(["ps", "-axo", "pid=,ppid=,pgid=,rss=,stat="], capture_output=True, text=True).stdout.splitlines():
        pid, ppid, pgid, rss, stat = line.split(None, 4)
        if stat.startswith("Z"):  # ended, and its parent did not read the exit code yet
            continue
        children.setdefault(int(ppid), []).append(int(pid))
        size[int(pid)], group[int(pid)], parent[int(pid)] = int(rss), int(pgid), int(ppid)
    found = [root] + [p for p, g in group.items() if g == root and p != root and group.get(parent[p]) != root]
    for pid in found:  # it grows
        found += [p for p in children.get(pid, []) if p not in found]
    return {p: size[p] for p in found if p in size}


def stop_tree(process: subprocess.Popen, timeout_s: float) -> None:
    """End a process that we started, with its descendants. The engine of Splash ends some seconds after its launcher.

    A parent gets the signal before its children. Else a with_server.py in the tree can see the end of its command first, and
    it then records a failed command and not a stop."""
    tree = list(process_tree(process.pid))
    for sig, wait_s in ((signal.SIGTERM, timeout_s), (signal.SIGKILL, 10)):
        for pid in tree:
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                pass
        end = time.monotonic() + wait_s
        while time.monotonic() < end:
            process.poll()
            alive = set(subprocess.run(["ps", "-axo", "pid=,stat="], capture_output=True, text=True).stdout.splitlines())
            running = {int(line.split()[0]) for line in alive if not line.split()[1].startswith("Z")}
            tree = [pid for pid in tree if pid in running]
            if not tree:
                return
            time.sleep(0.2)
        if sig == signal.SIGTERM:
            log(f"the server did not end in {timeout_s:g} s: SIGKILL to {sorted(tree)}")
    log(f"STILL RUNNING: {sorted(tree)}")


class Sampler(threading.Thread):
    """Memory samples, and the status page of the server, until stop()."""

    def __init__(self, args: argparse.Namespace, logs: Path, index: State):
        super().__init__(daemon=True)
        self.args, self.index, self.server = args, index, None
        self.memory_file = logs / f"{args.name}-mem.jsonl"
        self.status_file = logs / f"{args.name}-status.jsonl"
        self.samples: list[dict] = []
        self.done = threading.Event()
        if self.memory_file.exists() and self.memory_file.stat().st_size:  # an earlier start, for example before a pause
            self.memory_file.replace(logs / f"{args.name}-mem.before-{time.strftime('%Y%m%dT%H%M%S')}.jsonl")
        self.memory_file.write_text("")
        if args.status_path:
            self.status_file.write_text("")
        self.sample()  # before the server starts: memory_after_load.py and the swap growth count from here

    def sample(self) -> None:
        sample = {"t": int(time.time()), **rig_state.memory(), "server": self.args.name, "server_rss_gb": 0.0}
        if self.server:
            sample["server_rss_gb"] = round(sum(process_tree(self.server.pid).values()) * 1024 / 1e9, 2)
        self.samples.append(sample)
        with self.memory_file.open("a") as f:
            f.write(json.dumps(sample) + "\n")

    def status(self) -> None:
        try:
            page = json.loads(get(f"http://127.0.0.1:{self.args.port}{self.args.status_path}"))
        except (OSError, ValueError):
            return
        with self.status_file.open("a") as f:
            f.write(json.dumps({"t": time.time(), "status": page}) + "\n")

    def run(self) -> None:
        while not self.done.wait(SAMPLE_S):
            try:
                self.sample()
                if self.args.status_path:
                    self.status()
                self.index.flush()  # a change that could not be written before
            except Exception as error:  # a lost sample must not end the measurement
                log(f"sample failed: {error}")

    def stop(self) -> dict:
        self.done.set()
        if self.is_alive():
            self.join(timeout=30)
        return {
            "ram_peak_gb": max(s["wired_gb"] for s in self.samples),
            "swap_delta_gb": round(self.samples[-1]["swap_used_gb"] - self.samples[0]["swap_used_gb"], 2),
            "mem_free_min_gb": min(s["free_gb"] for s in self.samples),
            "mem_samples": len(self.samples),
        }


class Sensors(threading.Thread):
    """The sensors of macmon and the speed of the SSD until stop(). Without macmon the file stays empty, and the run goes on. `more` gives other
    fields for each row."""

    def __init__(self, path: Path, more: Callable[[], dict] = dict):
        super().__init__(daemon=True)
        self.path, self.more, self.process, self.stopping = path, more, None, False

    def run(self) -> None:
        try:
            self.path.touch()  # a new queue keeps the rows of the earlier one: its records need them
            ssd = rig_state.SsdSpeed()
            self.process = subprocess.Popen([rig_state.macmon(), "pipe", "--interval", str(int(SAMPLE_S * 1000))],
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                            text=True, start_new_session=True)
            if self.stopping:  # stop() did not see the process
                stop_tree(self.process, 5)
            for line in self.process.stdout:
                try:
                    now = json.loads(line)
                    row = {"t": round(time.time(), 1), "gpu_temp_c": now["temp"]["gpu_temp_avg"],
                           "gpu_power_w": now["gpu_power"], "gpu_use": now["gpu_usage"][1],
                           "chip_temp_c": rig_state.chip_temperature(now["temp"]), "cpu_use": now.get("cpu_usage_pct"),
                           "sys_power_w": now.get("sys_power"), "chip_power_w": now.get("chip_power", now.get("all_power")), **ssd(), **self.more()}
                except Exception:  # a row that cannot be read is left out
                    continue
                with self.path.open("a") as f:
                    f.write(json.dumps(row) + "\n")
            if not self.stopping:
                log("no more sensors: macmon ended")
        except Exception as error:  # a lost sensor must not end the measurement
            log(f"no sensors: {error}")

    def stop(self) -> None:
        """No exception: the model server must end after this."""
        self.stopping = True
        try:
            if self.process:
                stop_tree(self.process, 5)
        except Exception as error:
            log(f"macmon can still run: {error}")


def get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=3) as response:
        return response.read().decode()


def check_version(command: list[str], want: str) -> None:
    done = subprocess.run([command[0], "--version"], capture_output=True, text=True)
    got = (done.stdout + done.stderr).strip()
    if want not in [word.lstrip("v") for word in got.split()]:
        raise Stop(65, f"version {want} expected, {command[0]} says: {got[:200]}")


def wait_for_memory(need_gb: float) -> None:
    end = time.monotonic() + MEMORY_WAIT_S
    while (free := rig_state.memory()["free_gb"]) < need_gb:
        if time.monotonic() >= end:
            raise Stop(75, f"{free:.1f} GB of memory free, {need_gb:g} GB needed. Something else holds the memory")
        time.sleep(2)


def wait_until_ready(server: subprocess.Popen, port: int, timeout_s: float, log_file: Path) -> list[str]:
    """The model ids that the server lists."""
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        if server.poll() is not None:
            raise Stop(69, f"the server ended with exit {server.returncode} before it was ready; see {log_file}")
        try:
            return [m["id"] for m in json.loads(get(f"http://127.0.0.1:{port}/v1/models"))["data"]]
        except (OSError, ValueError, KeyError, TypeError):
            time.sleep(1)
    raise Stop(69, f"the server was not ready after {timeout_s:g} s; see {log_file}")


def select_model(ids: list[str], want: str | None) -> str:
    if want:
        if want not in ids:
            raise Stop(69, f"the server does not have the model {want}. It has {ids}")
        return want
    if len(ids) != 1:
        raise Stop(69, f"the server has {len(ids)} models, so --model-id is necessary: {ids}")
    return ids[0]


def shell(command: str, campaign: Path, env: dict[str, str]) -> int:
    child = None
    try:
        with hold_signals():
            child = subprocess.Popen(["bash", "-c", command], cwd=campaign, env=env, stdin=subprocess.DEVNULL,
                                     start_new_session=True)
        return child.wait()
    finally:
        if child and child.returncode is None:  # a signal ended the wait
            stop_tree(child, 10)


def number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def earlier_starts(runs: Path, name: str) -> list[dict]:
    """The rows of runs.jsonl for the earlier starts of this name. A row that is not complete is left out."""
    found = []
    for line in runs.read_text(encoding="utf-8").split("\n") if runs.exists() else []:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("name") == name and number(row.get("wall_start")) and number(row.get("wall_end")):
            found.append(row)
    return found


def ended_at(record: dict) -> float | None:
    """When the record was written, in epoch seconds: its wall_end, or its timestamp (AGENTS.md)."""
    if number(record.get("wall_end")):
        return record["wall_end"]
    try:
        return datetime.fromisoformat(record["timestamp"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return None


def measured(calculate: Callable[[], object], other: object) -> object:
    """What it calculates, or `other` after an error: the energy must not lose a record or change the exit code."""
    try:
        return calculate()
    except Exception as error:
        log(f"no energy: {error!r}")
        return other


def attach(out: Path, memory: dict, rows: list | None = None, earlier: list[dict] = (), since: float = 0) -> None:
    """Put the memory of the run in each record of OUT, and its energy from the rows of the sensors (energy.read_rows) in each one that has
    its times. A command that goes on after an interruption also writes the records of the `earlier` starts: each one gets the memory of the
    start that made it. A record from before `since`, the start of this run, that no earlier start has gets null: the system killed its
    start, and nobody wrote its memory. A line that is not a JSON object stays as it is."""
    unknown = dict.fromkeys(memory)
    if not out.exists():
        return
    lines, records = [], []
    for line in out.read_text(encoding="utf-8").split("\n"):  # splitlines() also cuts at U+2028
        if not line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            record = None
        lines.append(line)
        records.append(record if isinstance(record, dict) else None)
    used = measured(lambda: energy.of_records(records, rows or []), [None] * len(records))
    for i, record in enumerate(records):
        if record is not None:
            timed = "wall_start" in record and "wall_end" in record
            more = {"energy_wh": None if used[i] is None else round(used[i], 5)} if timed else {}
            t = ended_at(record)
            other = memory if t is None or t >= since else unknown
            start = next((r for r in earlier if t is not None and r["wall_start"] <= t <= r["wall_end"]), other)
            lines[i] = json.dumps({**record, **{key: start[key] for key in memory if key in start}, **more}, ensure_ascii=False)
    part = out.with_suffix(".part")
    part.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    part.replace(out)


def run(args: argparse.Namespace) -> int:
    if args.expect_version:
        check_version(args.server, args.expect_version)
    reason = rig_state.running_server(args.port)
    if reason:
        raise Stop(69, f"another model server runs, and this script does not stop it. {reason}")

    index, step = State(args.campaign), args.name
    queue = state.from_env()
    if queue and queue[0].path == index.path:  # the queue writes the start and the end of its step
        try:
            return measure(args, *queue)
        finally:
            queue[0].step(queue[1], stage=None)
    code, reason = 1, "error"
    try:
        index.start_runner("server", None)
        index.begin_step(step)
        code, reason = measure(args, index, step), None
        return code
    except Stop as stop:
        code, reason = stop.code, None
        raise
    except SystemExit:
        code, reason = None, "signal"
        raise
    finally:
        index.end_step(step, code)
        index.end_runner("stopped" if reason else "done", reason)
        recordings.try_save(args.campaign)


def measure(args: argparse.Namespace, index: State, step: str) -> int:
    results, logs = args.campaign / "results", args.campaign / "logs"
    out, server_log = results / f"{args.name}.jsonl", logs / f"{args.name}-server.log"
    files = {"records": f"results/{out.name}", "memory": f"logs/{args.name}-mem.jsonl", "server_log": f"logs/{server_log.name}"}
    if args.status_path:
        files["engine_status"] = f"logs/{args.name}-status.jsonl"
    if args.sensors:
        files["sensors"] = f"logs/{args.name}-sensors.jsonl"  # else the energy comes from the rows of the queue
    if args.live_text:
        files["text"] = f"logs/{args.name}-text.jsonl"
    index.step(step, stage="wait_memory", run=args.name, model_id=None, server_command=args.server,
               parts_total=args.parts, files=files)
    wait_for_memory(args.min_free_gb)
    results.mkdir(parents=True, exist_ok=True)
    logs.mkdir(parents=True, exist_ok=True)
    if out.exists():
        old = logs / f"{args.name}.before-{time.strftime('%Y%m%dT%H%M%S')}.jsonl"
        out.replace(old)
        log(f"{out.name} existed: moved to {old}")

    record = {
        "record_type": "run", "name": args.name, "server_command": args.server, "run_command": args.run,
        "tools_commit": git("rev-parse", "HEAD"), "tools_changed": bool(git("status", "--porcelain", "--", "tools")),
        "live_text": args.live_text, "wall_start": time.time(),
    }
    server, code = None, 1
    sampler = Sampler(args, logs, index)
    sensors = Sensors(logs / f"{args.name}-sensors.jsonl") if args.sensors else None
    try:
        try:
            index.step(step, stage="load")
            log(f"{args.name}: starting the server, log in {server_log}")
            with server_log.open("w") as f, hold_signals():
                server = subprocess.Popen(args.server, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                          start_new_session=True)
            sampler.server = server
            sampler.start()
            if sensors:
                sensors.start()
            model = select_model(wait_until_ready(server, args.port, args.ready_timeout, server_log), args.model_id)
            record.update(model_id=model, load_s=round(time.time() - record["wall_start"], 1))
            log(f"{args.name}: ready after {record['load_s']} s, model {model}")
            url = f"http://127.0.0.1:{args.port}"
            env = {**os.environ, "SERVER_URL": url, "BASE_URL": f"{url}/v1", "MODEL_ID": model, "NAME": args.name,
                   "OUT": str(out), "RESULTS": str(results), "LOGS": str(logs), "BENCH_STATE": str(index.path), "BENCH_STEP": step}
            env.pop("LIVE_TEXT", None)
            if args.live_text:
                env["LIVE_TEXT"] = str(args.campaign / files["text"])
            if args.ready_check:
                index.step(step, stage="ready_check", model_id=model)
            if args.ready_check and shell(args.ready_check, args.campaign, env) != 0:
                raise Stop(70, "the ready check failed")
            index.step(step, stage="measure", model_id=model)
            code = shell(args.run, args.campaign, env)
            if server.poll() is not None:
                log(f"{args.name}: THE SERVER ENDED DURING THE RUN, exit {server.returncode}; see {server_log}")
                code = code or 69
        finally:  # not in the cleanup below: a signal that arrives before this call ends raises, and must not skip the cleanup
            ignore_signals()
    except (Stop, SystemExit) as stop:
        code = stop.code
        raise
    finally:
        try:
            index.step(step, stage="stop_server")
            memory = sampler.stop()
            if sensors:
                sensors.stop()
        finally:  # whatever fails above, the model server must not stay
            if server:
                stop_tree(server, args.stop_timeout)
        rows = measured(lambda: energy.read_rows(args.campaign / files.get("sensors", state.SENSORS)), [])
        attach(out, memory, rows, earlier_starts(results / "runs.jsonl", args.name), record["wall_start"])
        end = time.time()
        used = measured(lambda: energy.energy(rows, record["wall_start"], end), None)
        record.update(memory, wall_end=end, exit_code=code, energy_wh=None if used is None else round(used, 5),
                      power_mean_w=None if used is None else round(used * 3600 / (end - record["wall_start"]), 1))
        with (results / "runs.jsonl").open("a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        log(f"{args.name}: exit {code}, wired peak {memory['ram_peak_gb']} GB, swap {memory['swap_delta_gb']:+} GB")
    return code


def parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     usage="with_server.py --campaign DIR --name NAME --port N --run COMMAND [options] "
                                           "-- SERVER COMMAND...")
    parser.error = lambda message: (_ for _ in ()).throw(Stop(64, message))
    parser.add_argument("--campaign", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--ready-check")
    parser.add_argument("--model-id")
    parser.add_argument("--expect-version")
    parser.add_argument("--status-path")
    parser.add_argument("--parts", type=int)
    parser.add_argument("--sensors", action="store_true")
    parser.add_argument("--live-text", action="store_true")
    parser.add_argument("--min-free-gb", type=float, default=82)
    parser.add_argument("--ready-timeout", type=float, default=900)
    parser.add_argument("--stop-timeout", type=float, default=60, help=argparse.SUPPRESS)
    parser.add_argument("--print", action="store_true")
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:split])
    args.server = argv[split + 1:]
    args.campaign = args.campaign.resolve()
    if not args.server:
        parser.error("the server command goes after --")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.name) or args.name == "runs":
        parser.error(f"not a valid name: {args.name}")
    if args.parts is not None and args.parts < 1:
        parser.error("--parts is 1 or more")
    if not args.campaign.is_dir():
        parser.error(f"no such folder: {args.campaign}")
    return args


def main(argv: list[str]) -> int:
    exit_on_signal()
    try:
        args = parse(argv)
        if args.print:
            print(json.dumps({k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items() if k != "print"}, indent=2))
            return 0
        return run(args)
    except Stop as stop:
        print(f"with_server: {stop}", file=sys.stderr)
        return stop.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
