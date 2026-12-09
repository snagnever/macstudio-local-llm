"""Send the vision fixtures to an OpenAI-compatible server and grade the replies.

usage: vision_probe.py --base-url URL --model ID --fixtures D --out F [--timeout-s 1800]

One chat request per image, the image as a base64 data URI in an image_url part. Receipts: the prompt asks for
JSON {store, date, items: [{name, price}], total}; graded per field (store, date, total exact to the cent, item
recall = truth items whose name and price both appear). Sketches: the prompt asks for one HTML page; graded by
the expected element labels found in the returned HTML (a label that repeats must repeat). Sampling and effort:
none in the request (the server's provider profile applies); max_tokens 131072. F holds the grades and timings, not the reply text.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# No sampling or effort fields: the server (serve-vision.sh -> profiles.sh) sets them. Only the output cap is sent.
CAP = {"max_tokens": 131072}
RECEIPT_PROMPT = ("This is a photo of a store receipt. Read it and reply with JSON only, in this shape: "
                  '{"store": str, "date": "YYYY-MM-DD", "items": [{"name": str, "price": number}], "total": number}')
SKETCH_PROMPT = ("This is a hand-drawn wireframe of a web page. Build the page as one self-contained HTML file. "
                 "Label every box in the sketch with the same text it carries. Reply with the HTML only.")


def _strip_thinking(text: str) -> str:
    return text.rsplit("</think>", 1)[-1]


def parse_json_reply(text: str):
    """The first JSON object in a reply (fenced or bare), or None."""
    text = _strip_thinking(text)
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidates = [fenced.group(1)] if fenced else []
    start = text.find("{")
    if start >= 0:
        candidates.append(text[start:text.rfind("}") + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _num(value):
    try:
        return float(re.sub(r"[^\d.\-]", "", str(value)))
    except ValueError:
        return None


def _cents(value):
    n = _num(value)
    return None if n is None else round(n * 100)


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def grade_receipt(reply: str, truth: dict) -> dict:
    obj = parse_json_reply(reply)
    if obj is None:
        return {"json_ok": False, "store_ok": False, "date_ok": False, "total_ok": False,
                "item_recall": 0.0, "items_found": 0, "items_expected": len(truth["items"])}
    got = [it for it in obj.get("items") or [] if isinstance(it, dict)]
    found = 0
    for want in truth["items"]:
        found += any(_norm(want["name"]) == _norm(g.get("name", "")) and _cents(g.get("price")) ==
                     round(want["price"] * 100) for g in got)
    return {"json_ok": True,
            "store_ok": _norm(obj.get("store", "")) == _norm(truth["store"]),
            "date_ok": str(obj.get("date", "")).strip() == truth["date"],
            "total_ok": _cents(obj.get("total")) == round(truth["total"] * 100),
            "item_recall": found / len(truth["items"]), "items_found": found, "items_expected": len(truth["items"])}


def grade_sketch(reply: str, truth: dict) -> dict:
    page = _strip_thinking(reply).lower()
    wanted: dict = {}
    for label in truth["elements"]:
        wanted[label.lower()] = wanted.get(label.lower(), 0) + 1
    hits, missing = 0, []
    for label, n in wanted.items():
        have = min(page.count(label), n)
        hits += have
        if have < n:
            missing.append(label)
    return {"label_recall": hits / len(truth["elements"]), "labels_found": hits,
            "labels_expected": len(truth["elements"]), "missing": missing, "has_html": "<html" in page or "<div" in page}


def chat_url(base_url: str) -> str:
    base = base_url.rstrip("/")
    return base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")


def ask(base_url: str, model: str, prompt: str, image: Path, timeout_s: int) -> dict:
    """One request. Returns {"text", "wall_s", "output_tokens"}."""
    uri = "data:image/png;base64," + base64.b64encode(Path(image).read_bytes()).decode()
    body = {"model": model, "stream": False, **CAP,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt},
                                                      {"type": "image_url", "image_url": {"url": uri}}]}]}
    req = urllib.request.Request(chat_url(base_url), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer local"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = json.loads(resp.read().decode())
    msg = (data.get("choices") or [{}])[0].get("message") or {}
    return {"text": msg.get("content") or "", "wall_s": round(time.monotonic() - t0, 1),
            "output_tokens": (data.get("usage") or {}).get("completion_tokens")}


def run(base_url: str, model: str, fixtures: Path, timeout_s: int = 1800) -> dict:
    fixtures = Path(fixtures)
    truth = json.loads((fixtures / "truth.json").read_text())
    results = []
    jobs = [("receipt", RECEIPT_PROMPT, grade_receipt, t) for t in truth["receipts"]]
    jobs += [("sketch", SKETCH_PROMPT, grade_sketch, t) for t in truth["sketches"]]
    for kind, prompt, grader, t in jobs:
        entry = {"id": t["id"], "kind": kind}
        try:
            reply = ask(base_url, model, prompt, fixtures / t["image"], timeout_s)
            entry.update(grader(reply["text"], t), wall_s=reply["wall_s"], output_tokens=reply["output_tokens"])
        except (urllib.error.URLError, OSError, ValueError) as exc:
            entry["error"] = str(exc)[:200]
        results.append(entry)
    receipts = [r for r in results if r["kind"] == "receipt" and "error" not in r]
    sketches = [r for r in results if r["kind"] == "sketch" and "error" not in r]
    mean = lambda rows, k: round(sum(r[k] for r in rows) / len(rows), 3) if rows else None  # noqa: E731
    summary = {"receipts_total_ok": sum(r["total_ok"] for r in receipts), "receipts": len(receipts),
               "receipts_item_recall": mean(receipts, "item_recall"),
               "sketches_label_recall": mean(sketches, "label_recall"), "errors": sum("error" in r for r in results)}
    return {"model": model, "summary": summary, "results": results}


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--fixtures", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--timeout-s", type=int, default=1800)
    a = ap.parse_args(argv)
    report = run(a.base_url, a.model, a.fixtures, a.timeout_s)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report["summary"]))
    return 0 if report["summary"]["errors"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
