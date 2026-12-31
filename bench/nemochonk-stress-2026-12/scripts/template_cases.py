#!/usr/bin/env python3
"""Test 0, step 1: ask the server for the prompt that it makes from each conversation, and for its tokens. No answer is generated.

usage: template_cases.py --base-url URL --model ID --out FILE

One JSON line per conversation: the prompt of /apply-template, the tokens of /tokenize, and the number of tokens that
/v1/chat/completions/count_tokens gives for the same request. template_compare.py compares them with mistral_common.
Python 3.9 (the rig's) and no dependency.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request

WEATHER = {"type": "function", "function": {
    "name": "get_weather", "description": "Get the weather of a city.",
    "parameters": {"type": "object", "properties": {"city": {"type": "string", "description": "Name of the city"},
                                                    "days": {"type": "integer", "minimum": 1}}, "required": ["city"]}}}
EDIT = {"type": "function", "function": {
    "name": "edit_file", "description": "Change a file: replace \"old\" with \"new\". Accents such as ç and symbols such as < & > stay.",
    "parameters": {"type": "object", "properties": {
        "path": {"type": "string"},
        "changes": {"type": "array", "items": {"type": "object", "properties": {"old": {"type": "string"}, "new": {"type": "string"}}}},
        "dry_run": {"type": "boolean", "default": False}}, "required": ["path", "changes"], "additionalProperties": False}}}
TOOLS = [WEATHER, EDIT]


def call(number: int, name: str, arguments: dict) -> dict:
    return {"id": f"call{number:05d}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)}}


def result(number: int, text: str) -> dict:
    return {"role": "tool", "tool_call_id": f"call{number:05d}", "content": text}


SYSTEM = {"role": "system", "content": "You are a careful assistant.\nUse a tool when it helps."}
LONG = "\n\n".join(f"## Rule {n}\n\n- Read the file before you change it, and keep its style ({n}).\n- Do not invent a flag: `--rule-{n}`.\n"
                   f"```bash\ngrep -n \"rule {n}\" docs/*.md | head -{n}\n```" for n in range(1, 161))
ONE = [SYSTEM, {"role": "user", "content": "What is the weather in São Paulo?"},
       {"role": "assistant", "content": "", "tool_calls": [call(1, "get_weather", {"city": "São Paulo", "days": 2})]},
       result(1, '{"temp_c": 27, "sky": "clear"}')]
TWO = [SYSTEM, {"role": "user", "content": "Compare Recife and Oslo."},
       {"role": "assistant", "content": "I look for both.", "tool_calls": [call(1, "get_weather", {"city": "Recife"}), call(2, "get_weather", {"city": "Oslo"})]},
       result(1, '{"temp_c": 30}'), result(2, '{"temp_c": -4}')]
FAILED = [SYSTEM, {"role": "user", "content": "Change the title of notes.md."},
          {"role": "assistant", "content": "", "tool_calls": [call(1, "edit_file", {"path": "notes.md", "changes": [{"old": "# A \"B\"", "new": "# Ação\n<x> & y"}], "dry_run": False})]},
          result(1, "Error: the text was not found.\nTraceback (most recent call last):\n  line 3\nExit code 1")]
THOUGHT = [SYSTEM, {"role": "user", "content": "What is the weather in Recife?"},
           {"role": "assistant", "reasoning_content": "The person wants the weather.\n\nI must use the tool.", "content": "",
            "tool_calls": [call(1, "get_weather", {"city": "Recife"})]},
           result(1, '{"temp_c": 30}'),
           {"role": "assistant", "reasoning_content": "30 degrees is hot.", "content": "It is 30 °C in Recife."},
           {"role": "user", "content": "And in Oslo?"}]

CASES = {
    "plain": {"messages": [SYSTEM, {"role": "user", "content": "Write a Python function that adds two numbers.\n\n```python\ndef add(a, b):\n```"}]},
    "no-system": {"messages": [{"role": "user", "content": "Olá! Qual é a capital da Noruega?"}]},
    "one-call": {"messages": ONE, "tools": TOOLS},
    "two-parallel-calls": {"messages": TWO, "tools": TOOLS},
    "tool-error": {"messages": FAILED, "tools": TOOLS},
    "earlier-thinking": {"messages": THOUGHT, "tools": TOOLS},
    "long-system": {"messages": [{"role": "system", "content": LONG}, *ONE[1:]], "tools": TOOLS},
}
# Not a part of the gate: it records what the server does with the option.
OPTIONS = {"earlier-thinking, preserve_thinking false": {**CASES["earlier-thinking"], "preserve_thinking": False}}


def post(url: str, body: dict) -> dict:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", required=True)
    a = parser.parse_args(argv)
    api = a.base_url.rstrip("/")
    root = api[:-3] if api.endswith("/v1") else api
    with open(a.out, "w", encoding="utf-8") as out:
        for name, request in {**CASES, **OPTIONS}.items():
            start = time.time()
            body = {"model": a.model, "reasoning_effort": "high", **request}
            prompt = post(f"{root}/apply-template", body)["prompt"]
            tokens = post(f"{root}/tokenize", {"content": prompt, "add_special": False})["tokens"]
            count = post(f"{api}/chat/completions/count_tokens", body)
            row = {"case": name, "prompt": prompt, "tokens": tokens, "count": count, "wall_start": start, "wall_end": time.time(),
                   "prompt_tokens": 0, "completion_tokens": 0}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"{name}: {len(tokens)} tokens")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
