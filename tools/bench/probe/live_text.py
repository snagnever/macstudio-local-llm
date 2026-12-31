"""Ask for a streamed answer, and write its text to a file while it comes. The live page of the campaigns reads the file.

The answer has the format of a whole one, so the caller does not see a difference. A file that cannot be written changes nothing.
Each line of the file is one row: {"t": epoch seconds, "question": n, "kind": ..., "value": ...}.

kind    value
start   null: the question goes to the server
read    [tokens of the prompt that the model has, tokens of the prompt, tokens from the cache]
think   the new text of the thinking
answer  the new text of the answer
end     true, or false when the answer did not come

After the end, the program that grades the answer can add its rows:
check   the number of tests, or null
test    the number of tests that ran
verdict {"correct": true, false or null, "done": ..., "of": ..., "reason": ...}
"""
import json
import sys
import time
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional
from urllib.request import Request, urlopen

from sse_client import delta_reasoning, iter_sse_json, stream_delta_fields

EVERY_S = 0.25  # a row has the text of this time, so a fast model does not make a write for each token


class Broken(Exception):
    """The answer did not come to its end."""


class Writer:
    def __init__(self, path: Path, question: object):
        self.question, self.kind, self.pieces, self.written, self.file = question, None, [], 0.0, None
        try:
            self.file = open(path, "a", encoding="utf-8")
        except OSError as error:
            self.fail(error)

    def fail(self, error: Exception) -> None:
        self.file = None
        print(f"the live text is not written: {error!r}", file=sys.stderr)

    def row(self, kind: str, value: object) -> None:
        self.flush()
        self.write(kind, value)

    def add(self, kind: str, text: str) -> None:
        if not text:
            return
        if kind != self.kind:
            self.flush()
            self.kind = kind
        self.pieces.append(text)
        if time.monotonic() - self.written >= EVERY_S:
            self.flush()

    def flush(self) -> None:
        if self.pieces:
            self.write(self.kind, "".join(self.pieces))
            self.pieces = []

    def write(self, kind: Optional[str], value: object) -> None:
        self.written = time.monotonic()
        if not self.file:
            return
        try:
            self.file.write(json.dumps({"t": round(time.time(), 3), "question": self.question, "kind": kind, "value": value}) + "\n")
            self.file.flush()
        except (OSError, ValueError) as error:
            self.fail(error)

    def end(self, complete: bool) -> None:
        self.row("end", complete)
        if self.file:
            self.file.close()


class Grading(Writer):
    """The rows of the grader, after the text of the answer."""

    def __init__(self, path: Path, question: object):
        super().__init__(path, question)
        self.done = None  # the number of tests that has no row yet

    def begin(self, of: Optional[int]) -> None:
        self.row("check", of)

    def ran(self, done: int) -> None:
        self.done = done
        if time.monotonic() - self.written >= EVERY_S:
            self.flush()

    def flush(self) -> None:
        if self.done is not None:
            self.write("test", self.done)
            self.done = None

    def verdict(self, correct: Optional[bool], detail: dict) -> None:
        self.row("verdict", {"correct": correct, **detail})
        if self.file:
            self.file.close()


def in_time(response: Any, until: float) -> Iterator[bytes]:
    """The lines of the response until this time. A line with no text, which keeps the connection open, counts too."""
    connection = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
    while True:
        left = until - time.monotonic()
        if left <= 0:
            raise TimeoutError("timed out")
        if connection and not response.isclosed():
            connection.settimeout(left)
        line = response.readline()
        if not line:
            return
        yield line


def follow(chunks: Iterable[dict[str, Any]], writer: Writer) -> Iterator[dict[str, Any]]:
    """The same chunks. Their text goes to the writer."""
    for chunk in chunks:
        if chunk.get("error"):
            error = chunk["error"]
            raise Broken(f"the server ended the stream: {error.get('code') or error.get('type') if isinstance(error, dict) else error}")
        progress = chunk.get("prompt_progress")
        if isinstance(progress, dict):
            writer.row("read", [progress.get("processed"), progress.get("total"), progress.get("cache")])
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            writer.add("think", delta_reasoning(delta))
            writer.add("answer", delta.get("content") or "")
        yield chunk


def ask(url: str, body: dict[str, Any], question: object, path: Path, timeout_s: float) -> dict[str, Any]:
    """Send one chat request. `timeout_s` is the limit of the whole answer, as it is without a stream."""
    data = json.dumps({**body, "stream": True, "stream_options": {"include_usage": True}, "return_progress": True}).encode()
    writer, complete, until = Writer(path, question), False, time.monotonic() + timeout_s
    writer.row("start", None)
    try:
        with urlopen(Request(url, data=data, headers={"Content-Type": "application/json"}), timeout=timeout_s) as response:
            fields = stream_delta_fields(follow(iter_sse_json(in_time(response, until)), writer))
            omlx = (response.headers.get("Server") or "").startswith("uvicorn")
        if fields["finish_reason"] is None:
            raise Broken("the stream ended before the answer")
        if not fields["usage"]:  # the connection ended: without the numbers of the tokens, the record is wrong
            raise Broken("the stream ended before the number of tokens")
        complete = True
    finally:
        writer.end(complete)
    # oMLX strips a whole answer and not a streamed one. The two must give the same text to the graders.
    content = fields["content"].strip() if omlx else fields["content"]
    return {"choices": [{"finish_reason": fields["finish_reason"], "message": {"content": content, "reasoning_content": fields["reasoning"]}}],
            "usage": fields["usage"]}
