#!/usr/bin/env python3
"""Check that a server reads images: one answer per image, graded. Python 3.9 (the rig's) and no dependency.

usage: vision_probe.py --base-url URL/v1 --model ID --arm A --runtime-revision V --fixtures DIR --output F.jsonl

DIR has truth.json and its images: "receipts" (store, date, items, total) and "sketches" (elements). The images of
bench/qwen4-vs-flashnext-2026-12/results/vision-fixtures/ are easy: they show that images work, not how well a model reads.
The requests, in this order:
  receipt   one per receipt, for JSON. Right: the store, the date, the total and every item with its price
  sketch    one per sketch, for an HTML page. Right: every label of the sketch is in the page
  tool      the first receipt and one tool. Right: a call of that tool with the total of the receipt
  messages  the second receipt in the Anthropic format (/v1/messages). Right: as "receipt"
No request sends an effort or a sampling value: the defaults of the server apply. One JSONL record per request.
Exit 3 when a request failed. A wrong answer is not an error: the caller counts "correct".
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

RECEIPT = ("This is a photo of a store receipt. Read it and reply with JSON only, in this shape: "
           '{"store": str, "date": "YYYY-MM-DD", "items": [{"name": str, "price": number}], "total": number}')
SKETCH = ("This is a hand-drawn wireframe of a web page. Build the page as one self-contained HTML file. "
          "Label every box in the sketch with the same text it carries. Reply with the HTML only.")
TOOL = "Read this receipt and save its total with the tool."
SAVE_TOTAL = {"type": "function", "function": {"name": "save_total", "description": "Save the total of a receipt.", "parameters": {
    "type": "object", "properties": {"total": {"type": "number"}}, "required": ["total"]}}}


def norm(value) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def cents(value) -> int | None:
    try:
        return round(float(re.sub(r"[^\d.\-]", "", str(value))) * 100)
    except ValueError:
        return None


def json_reply(text: str) -> dict:
    """The JSON object in a reply, with or without a code fence. An empty dict when there is none."""
    text = text.rsplit("</think>", 1)[-1]
    try:
        value = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def grade_receipt(text: str, truth: dict) -> list[str]:
    """The fields that are wrong."""
    got = json_reply(text)
    items = {(norm(i.get("name")), cents(i.get("price"))) for i in got.get("items") or [] if isinstance(i, dict)}
    wrong = [f"item {i['name']}" for i in truth["items"] if (norm(i["name"]), cents(i["price"])) not in items]
    wrong += ["store"] * (norm(got.get("store")) != norm(truth["store"]))
    wrong += ["date"] * (str(got.get("date")).strip() != truth["date"])
    return wrong + ["total"] * (cents(got.get("total")) != cents(truth["total"]))


def grade_sketch(text: str, truth: dict) -> list[str]:
    """The labels that are missing. A label that repeats in the sketch must repeat in the page."""
    page, labels = text.rsplit("</think>", 1)[-1].lower(), [label.lower() for label in truth["elements"]]
    return [f"label {label}" for label in sorted(set(labels)) if page.count(label) < labels.count(label)]


def grade_tool(message: dict, truth: dict) -> list[str]:
    calls = message.get("tool_calls") or []
    if len(calls) != 1 or calls[0]["function"]["name"] != "save_total":
        return ["tool call"]
    return ["total"] * (cents(json_reply(calls[0]["function"]["arguments"]).get("total")) != cents(truth["total"]))


def requests(truth: dict, fixtures: Path, model: str, max_tokens: int) -> list[tuple]:
    """(kind, id, path, body, grader) of each request."""
    def image(entry: dict) -> str:
        return base64.b64encode((fixtures / entry["image"]).read_bytes()).decode()

    def chat(entry: dict, prompt: str, **more) -> dict:
        return {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image(entry)}"}}]}], **more}

    def text(grade, entry):
        return lambda message: grade(message.get("content") or "", entry)

    out = [("receipt", r["id"], "/chat/completions", chat(r, RECEIPT), text(grade_receipt, r)) for r in truth["receipts"]]
    out += [("sketch", s["id"], "/chat/completions", chat(s, SKETCH), text(grade_sketch, s)) for s in truth["sketches"]]
    first, second = truth["receipts"][:2]
    out.append(("tool", first["id"], "/chat/completions", chat(first, TOOL, tools=[SAVE_TOTAL]), lambda m: grade_tool(m, first)))
    body = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image(second)}},
        {"type": "text", "text": RECEIPT}]}]}
    out.append(("messages", second["id"], "/messages", body, text(grade_receipt, second)))
    return out


def ask(url: str, body: dict, timeout: float) -> tuple[dict, int | None, int | None]:
    """The message, the prompt tokens and the output tokens, from either API format."""
    request = Request(url, data=json.dumps(body).encode(), method="POST",
                      headers={"Content-Type": "application/json", "anthropic-version": "2023-06-01"})
    with urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read())
    usage = data.get("usage") or {}
    if "choices" in data:
        return data["choices"][0]["message"], usage.get("prompt_tokens"), usage.get("completion_tokens")
    content = "".join(part.get("text", "") for part in data["content"] if part.get("type") == "text")
    return {"content": content}, usage.get("input_tokens"), usage.get("output_tokens")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--base-url", "--model", "--arm", "--runtime-revision"):
        parser.add_argument(name, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-tokens", type=int, default=32768)
    parser.add_argument("--timeout", type=float, default=900)
    args = parser.parse_args(argv)
    truth, failed = json.loads((args.fixtures / "truth.json").read_text()), 0
    for kind, name, path, body, grade in requests(truth, args.fixtures, args.model, args.max_tokens):
        record = {"record_type": "vision", "arm": args.arm, "runtime_revision": args.runtime_revision, "model_id": args.model,
                  "kind": kind, "id": name, "wall_start": time.time(), "correct": False, "wrong": [], "error": None,
                  "prompt_tokens": None, "completion_tokens": None}
        try:
            message, record["prompt_tokens"], record["completion_tokens"] = ask(args.base_url.rstrip("/") + path, body, args.timeout)
            record["wrong"] = grade(message)
            record["correct"] = not record["wrong"]
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            record["error"], failed = f"{type(error).__name__}: {error}"[:300], failed + 1
        record["wall_end"] = time.time()
        with args.output.open("a") as f:
            f.write(json.dumps(record) + "\n")
        print(f"{kind} {name}: {'ok' if record['correct'] else record['error'] or 'wrong: ' + ', '.join(record['wrong'])}", flush=True)
    return 3 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
