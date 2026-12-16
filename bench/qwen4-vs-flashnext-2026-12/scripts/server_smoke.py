#!/usr/bin/env python3
"""Stage P: server smoke of an arm before its Longtail-SWE tasks (Splash 1.8.2). Python 3.9 stdlib.

usage: server_smoke.py --base-url URL --model ID --out FILE.json
Checks, against a running server (run-arm.sh --exec), with no sampling and no effort in the request (the server's
defaults hold):
  1. tool call: a request that offers one tool (read_file) and asks for a file must return a tool call to
     read_file with JSON arguments that name the file;
  2. coherent answer: turn 1 has a ~6K-token prefix of numbered records and asks for the key of one record; the
     answer must hold that key;
  3. prefix cache: turn 2 repeats turn 1, adds the answer and asks for another key; usage.prompt_tokens_details
     .cached_tokens must be > 0 and the answer must hold the second key.
It records decode tok/s of each turn (completion tokens / time after the first token), the time to the first
token, and the peak RSS of the Splash engine and the peak wired memory of the Mac while it runs.
An HTTP error is recorded with its status and the "code" of the error body; the text of the message is not
compared (Splash 1.8.2 changed the text of 503 runtime_unavailable).
Exit 0 when the 3 checks pass, 1 when one fails.
"""
import argparse
import json
import random
import subprocess
import threading
import time
import urllib.error
import urllib.request

PAGE = 16384


class Peak(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.rss_gb = 0.0; self.wired_gb = 0.0; self.stop = False

    def run(self):
        while not self.stop:
            try:
                out = subprocess.run(["ps", "-axo", "rss=,command="], capture_output=True, text=True).stdout
                rss = sum(int(l.split(None, 1)[0]) for l in out.splitlines() if "serve-native" in l)
                self.rss_gb = max(self.rss_gb, rss * 1024 / 1e9)
                vm = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
                for l in vm.splitlines():
                    if l.startswith("Pages wired down"):
                        self.wired_gb = max(self.wired_gb, int(l.split()[-1].rstrip(".")) * PAGE / 1e9)
            except Exception:
                pass
            time.sleep(1)


def chat(base, body, timeout=1800):
    """Stream one chat completion; returns dict(content, reasoning, tool_calls, usage, ttft_s, total_s, error)."""
    body = dict(body, stream=True, stream_options={"include_usage": True})
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    res = {"content": "", "reasoning": "", "tool_calls": {}, "usage": None, "ttft_s": None, "error": None}
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                ev = json.loads(data)
                if ev.get("error"):
                    res["error"] = {"code": (ev["error"] or {}).get("code")}
                    break
                if ev.get("usage"):
                    res["usage"] = ev["usage"]
                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    if res["ttft_s"] is None and (d.get("content") or d.get("reasoning_content") or d.get("tool_calls")):
                        res["ttft_s"] = time.time() - t0
                    res["content"] += d.get("content") or ""
                    res["reasoning"] += d.get("reasoning_content") or ""
                    for tc in d.get("tool_calls") or []:
                        slot = res["tool_calls"].setdefault(tc.get("index", 0), {"name": "", "arguments": ""})
                        fn = tc.get("function") or {}
                        slot["name"] += fn.get("name") or ""
                        slot["arguments"] += fn.get("arguments") or ""
    except urllib.error.HTTPError as e:
        code = None
        try:
            code = (json.loads(e.read().decode()).get("error") or {}).get("code")
        except Exception:
            pass
        res["error"] = {"status": e.code, "code": code}
    except Exception as e:  # connection reset, timeout
        res["error"] = {"status": None, "code": type(e).__name__}
    res["total_s"] = time.time() - t0
    res["tool_calls"] = list(res["tool_calls"].values())
    u = res["usage"] or {}
    n = u.get("completion_tokens") or 0
    dec = res["total_s"] - (res["ttft_s"] or 0)
    res["decode_tps"] = round(n / dec, 1) if n and dec > 0 else None
    res["cached_tokens"] = ((u.get("prompt_tokens_details") or {}).get("cached_tokens"))
    return res


def records(n=400, seed=7):
    rnd = random.Random(seed)
    keys = {}
    lines = []
    for i in range(1, n + 1):
        k = "".join(rnd.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
        keys[i] = k
        lines.append(f"Record {i:03d}: warehouse {rnd.randint(1, 40)}, shelf {rnd.randint(1, 900)}, "
                     f"verified key {k}, checked by operator {rnd.randint(100, 999)}.")
    return "\n".join(lines), keys


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-tokens", type=int, default=16384)
    a = ap.parse_args(argv)
    peak = Peak(); peak.start()
    out = {"model": a.model, "checks": {}}

    tools = [{"type": "function", "function": {
        "name": "read_file", "description": "Read a text file from the repository and return its content.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string", "description": "file path"}},
                       "required": ["path"]}}}]
    t = chat(a.base_url, {"model": a.model, "max_tokens": a.max_tokens, "tools": tools, "messages": [
        {"role": "user", "content": "Open the file src/config/settings.toml and tell me the value of port. "
                                    "Use the tool to read it."}]})
    ok = False
    for tc in t["tool_calls"]:
        try:
            ok = ok or (tc["name"] == "read_file" and "settings.toml" in json.loads(tc["arguments"]).get("path", ""))
        except ValueError:
            pass
    out["tool_call"] = {k: t[k] for k in ("tool_calls", "error", "usage", "ttft_s", "total_s", "decode_tps")}
    out["checks"]["tool_call"] = ok

    text, keys = records()
    sys_msg = {"role": "system", "content": "You answer questions about the audit records below.\n\n" + text}
    m1 = [sys_msg, {"role": "user", "content": "What is the verified key of Record 137? Answer with the key only."}]
    r1 = chat(a.base_url, {"model": a.model, "max_tokens": a.max_tokens, "messages": m1})
    m2 = m1 + [{"role": "assistant", "content": r1["content"]},
               {"role": "user", "content": "And the verified key of Record 311? Answer with the key only."}]
    r2 = chat(a.base_url, {"model": a.model, "max_tokens": a.max_tokens, "messages": m2})
    for name, r, want in (("turn1", r1, keys[137]), ("turn2", r2, keys[311])):
        out[name] = {k: r[k] for k in ("content", "error", "usage", "ttft_s", "total_s", "decode_tps", "cached_tokens")}
        out[name]["want"] = want
        out[name]["reasoning_chars"] = len(r["reasoning"])
    out["checks"]["coherent"] = keys[137] in r1["content"] and not r1["error"]
    out["checks"]["prefix_cache"] = bool(r2["cached_tokens"]) and keys[311] in r2["content"]
    peak.stop = True; time.sleep(1.2)
    out["peak_engine_rss_gb"] = round(peak.rss_gb, 2)
    out["peak_wired_gb"] = round(peak.wired_gb, 2)
    out["passed"] = all(out["checks"].values())
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"checks": out["checks"], "decode_tps": [r1["decode_tps"], r2["decode_tps"]],
                      "cached_tokens_turn2": r2["cached_tokens"], "peak_rss_gb": out["peak_engine_rss_gb"],
                      "peak_wired_gb": out["peak_wired_gb"]}))
    return 0 if out["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
