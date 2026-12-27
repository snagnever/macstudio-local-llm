"""Build a campaign with a run index in a folder, for the tests of the live page and for a look at the page."""
import json
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "bench")]
from state import State  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "rig_live"
FILES = {"line_log": "logs/lines/b1.log", "records": "results/r.jsonl", "memory": "logs/r-mem.jsonl",
         "engine_status": "logs/r-status.jsonl", "server_log": "logs/r-server.log"}


def lines(name):
    return [json.loads(line) for line in (FIXTURE / name).read_text().splitlines()]


class Campaign:
    """A campaign that this process runs, so its index says that it is live."""

    def __init__(self, folder: Path, name="alpha", title="Splash 1.7.7 against 1.6.1", start=True):
        self.dir = Path(folder) / name
        (self.dir / "logs").mkdir(parents=True)
        (self.dir / "results").mkdir()
        (self.dir / "campaign.yaml").write_text(f"title: {json.dumps(title)}\n")
        self.state = State(self.dir)
        self.tries = 0
        if start:
            self.state.start_runner("queue", "scripts/queue.txt", self.phases)

    @staticmethod
    def phases(document):
        document["phases"] = [{"id": "a", "title": "Two sessions of 256K", "queue": "scripts/queue.txt"},
                              {"id": "b", "title": None, "queue": "scripts/queue.txt"}]

    def step(self, name="b1", phase="a", stage="measure", files=FILES, **fields):
        """A new try of a step. It started long ago, so that the samples of the fixture belong to it."""
        self.tries += 1
        self.state.begin_step(name, phase, None)
        self.state.step(name, stage=stage, files=files, **{"started": float(self.tries), **fields})
        return self

    def finished(self, name, seconds, phase="a", code=0):
        """A step that ended before, with this duration."""
        self.state.begin_step(name, phase, None)
        self.state.end_step(name, code)
        self.edit(lambda d: self.find(d, name).update(started=1000.0, ended=1000.0 + seconds))
        return self

    @staticmethod
    def find(document, name):
        return next(s for s in document["steps"] if s["id"] == name)

    def edit(self, change):
        self.state.apply(change)

    def document(self):
        return json.loads(self.state.path.read_text())

    def add(self, key, *rows):
        with (self.dir / FILES[key]).open("a") as f:
            f.writelines(json.dumps(row) + "\n" for row in rows)

    def real(self, until=None):
        """The files of the real step, moved in time so that the last sample is of now (or `until`)."""
        samples = lines("status.jsonl")
        move = (until or time.time()) - samples[-1]["t"]
        for row in samples:
            t = row["t"] + move
            self.add("engine_status", {**row, "t": t})
            self.add("memory", {"t": int(t), "wired_gb": 90.5, "server": "r"})
        for row in lines("records.jsonl"):
            self.add("records", {**row, "wall_start": row["wall_start"] + move, "wall_end": row["wall_end"] + move})
        return self
