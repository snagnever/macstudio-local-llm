#!/usr/bin/env python3
"""Measure how long a second session waits while the first one generates. Python 3.9 (the rig's) and no dependency.

Two sessions with their own prefix fill the context, and their prompts are in the cache. In each round the writer starts a long
answer. When it has sent text for --lead-s seconds, the reader sends a warm tool turn with about 1024 new tokens.

One JSONL record per request, with "role":
  prime   the first prompt of a session, cold
  writer  max_gap_ms: the longest time between two pieces of its text; max_gap_beside_ms: the same, from the request of the reader on
  reader  ttft_ms, and "overlap": the writer still generated when the first token of the reader came. A round without it is not valid
Exit 3 when a request failed. usage: two_sessions.py --help. run-arm.sh runs it (probe "sessions").
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, os.environ.get("PROBE_DIR") or str(HERE.parents[2] / "tools/bench/probe"))
from cache_probe import RuntimeTokenizer, cached_tokens_from_usage, fixture_token_target  # noqa: E402
from fixtures import build_fixture, build_suffix  # noqa: E402
from sse_client import delta_piece, iter_sse_json  # noqa: E402

WRITER_TASK = ("Ignore the audit records. Write round {n} of a travel diary: a long, detailed text of at least 3000 words "
               "about one day in a harbor town. Start at once and do not stop early.")


def base(name: str, text: str) -> list[dict]:
    return [{"role": "system", "content": f"Session {name}. You are a deterministic audit assistant."},
            {"role": "user", "content": f"{text}\n\nKeep these records for the next questions."}]


def tool_turn(messages: list[dict], number: int, filler: str) -> list[dict]:
    """The round number comes first: the text after it is new to the cache in each round."""
    call = {"id": f"call_{number}", "type": "function", "function": {"name": "read_fixture", "arguments": '{"path":"audit.txt"}'}}
    return messages + [{"role": "assistant", "content": "", "tool_calls": [call]},
                       {"role": "tool", "tool_call_id": call["id"], "content": f"Round {number} of the reader. {filler}"}]


class Call:
    """One streamed request, with the time of each piece of text."""

    def __init__(self, args: argparse.Namespace, role: str, number: int, messages: list[dict], max_tokens: int):
        self.args, self.role, self.number = args, role, number
        self.body = {"model": args.model, "messages": messages, "max_tokens": max_tokens, "stream": True,
                     "stream_options": {"include_usage": True}, "temperature": args.temperature, "top_p": 0.95, "top_k": 20,
                     "min_p": 0.0, "reasoning_effort": args.reasoning_effort}
        self.times: list[float] = []
        self.first = threading.Event()  # also set when the request ends, so nobody waits for a failed one
        self.usage: dict = {}
        self.finish = self.error = None
        self.start = self.end = 0.0

    def run(self) -> "Call":
        request = Request(f"{self.args.base_url.rstrip('/')}/chat/completions", data=json.dumps(self.body).encode(),
                          headers={"Content-Type": "application/json"}, method="POST")
        self.start = time.time()
        try:
            with urlopen(request, timeout=self.args.timeout) as response:
                for chunk in iter_sse_json(response):
                    choice = (chunk.get("choices") or [{}])[0]
                    if delta_piece(choice.get("delta") or {}):
                        self.times.append(time.time())
                        self.first.set()
                    self.finish = choice.get("finish_reason") or self.finish
                    self.usage = chunk.get("usage") or self.usage
            if self.finish not in ("stop", "length"):
                self.error = f"stream_error:{self.finish}"
        except (OSError, ValueError) as error:  # HTTPError and URLError are OSError
            self.error = f"request: {error}"
        self.end = time.time()
        self.first.set()
        return self

    def gap_ms(self, since: float = 0.0) -> float | None:
        gaps = [b - a for a, b in zip(self.times, self.times[1:]) if b >= since]
        return max(gaps) * 1000 if gaps else None

    def record(self, **more) -> dict:
        a, prompt = self.args, int(self.usage.get("prompt_tokens") or 0)
        cached = cached_tokens_from_usage(self.usage)
        return {"record_type": "two_sessions", "role": self.role, "round": self.number, "arm": a.arm, "runtime": a.runtime,
                "runtime_revision": a.runtime_revision, "model_id": a.model, "model_revision": a.model_revision,
                "context_target": a.context, "decode_gap": a.decode_gap or None, "temperature": a.temperature,
                "reasoning_effort": a.reasoning_effort, "wall_start": self.start, "wall_end": self.end,
                "prompt_tokens": prompt, "completion_tokens": int(self.usage.get("completion_tokens") or 0),
                "cached_tokens": cached, "cache_hit_ratio": cached / prompt if prompt else 0.0,
                "ttft_ms": (self.times[0] - self.start) * 1000 if self.times else None,
                "finish_reason": self.finish, "error": self.error, **more}


def measure(args: argparse.Namespace, save) -> bool:
    """True when every request ended well."""
    encode = RuntimeTokenizer(args.base_url, args.model)
    text = build_fixture(fixture_token_target(args.context), encode).text
    filler, _ = build_suffix(1024, encode, "The audit continues. Answer in one short sentence.")
    first, second = base("alpha", text), base("bravo", text)
    for number, messages in enumerate((first, second), 1):
        call = Call(args, "prime", number, messages, 1).run()
        save(call.record())
        if call.error:
            return False
    good = True
    for number in range(1, args.rounds + 1):
        writer = Call(args, "writer", number, first + [{"role": "user", "content": WRITER_TASK.format(n=number)}], args.writer_tokens)
        thread = threading.Thread(target=writer.run)
        thread.start()
        writer.first.wait(args.timeout)
        time.sleep(args.lead_s)
        reader = Call(args, "reader", number, tool_turn(second, number, filler), 64).run()
        thread.join()
        overlap = bool(reader.times and writer.times and writer.times[-1] > reader.times[0])
        save(writer.record(max_gap_ms=writer.gap_ms(), max_gap_beside_ms=writer.gap_ms(reader.start)))
        save(reader.record(overlap=overlap))
        good = good and not writer.error and not reader.error
        time.sleep(args.pause_s)
    return good


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("base-url", "model", "arm", "runtime", "runtime-revision", "model-revision", "reasoning-effort"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--context", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--decode-gap", default="", help="recorded only: the server has the flag")
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--rounds", type=int, default=8)
    parser.add_argument("--writer-tokens", type=int, default=2048)
    parser.add_argument("--lead-s", type=float, default=2.0)
    parser.add_argument("--pause-s", type=float, default=2.0)
    parser.add_argument("--timeout", type=float, default=900)
    args = parser.parse_args(argv)
    with args.output.open("a", encoding="utf-8") as output:
        def save(record: dict) -> None:
            output.write(json.dumps(record) + "\n")
            output.flush()
            print(json.dumps(record), flush=True)

        return 0 if measure(args, save) else 3


if __name__ == "__main__":
    sys.exit(main())
