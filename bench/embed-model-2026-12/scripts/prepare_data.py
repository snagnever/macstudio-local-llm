# /// script
# dependencies = ["pyarrow"]
# ///
"""Download the retrieval sets at fixed revisions and write them as JSONL. usage: uv run prepare_data.py <output folder>

Output per set: corpus.jsonl and queries.jsonl ({"id", "text"}) and qrels.jsonl ({"q", "d", "s"}).
The Quati corpus is a sample: every judged passage, then random ones (seed 0) up to 5,000.
"""
import json
import random
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq

OUT = Path(sys.argv[1])
HUB = "https://huggingface.co/datasets"
QUATI, COSQA = ("MTEB-BR/Quati", "396da597371d"), ("mteb/cosqa", "86b74bdab735")
NANO = {"en": ("hakari-bench/NanoBEIR-en", "d3962aa8efe4"), "pt": ("hakari-bench/NanoBEIR-pt", "0f3a6f43b8a2")}


def table(repo, path):
    target = OUT / "raw" / repo[0].replace("/", "_") / path
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        url = f"{HUB}/{repo[0]}/resolve/{full_revision(repo)}/{path}"
        with urllib.request.urlopen(url, timeout=120) as response:
            target.write_bytes(response.read())
    return pq.read_table(target).to_pylist()


def full_revision(repo):
    """The Hub resolves only a full commit id, so expand the short one and check it."""
    with urllib.request.urlopen(f"https://huggingface.co/api/datasets/{repo[0]}/revision/{repo[1]}", timeout=60) as r:
        sha = json.load(r)["sha"]
    if not sha.startswith(repo[1]):
        raise SystemExit(f"{repo[0]}: revision {repo[1]} expected, found {sha}")
    return sha


def pick(row, *names):
    return next(row[n] for n in names if n in row)


def write(name, corpus, queries, qrels):
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    texts = {"corpus": corpus, "queries": queries}
    for part, rows in texts.items():
        with open(folder / f"{part}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                text = " ".join(t for t in (r.get("title"), r["text"]) if t)
                f.write(json.dumps({"id": str(pick(r, "_id", "id")), "text": text}, ensure_ascii=False) + "\n")
    with open(folder / "qrels.jsonl", "w", encoding="utf-8") as f:
        for r in qrels:
            row = {"q": str(pick(r, "query-id")), "d": str(pick(r, "corpus-id")), "s": float(r.get("score", 1))}
            f.write(json.dumps(row) + "\n")
    print(f"{name}: {len(corpus)} documents, {len(queries)} queries, {len(qrels)} judgments")


def nano(job):
    lang, name = job
    parts = [table(NANO[lang], f"{p}/{name}-00000-of-00001.parquet") for p in ("corpus", "queries", "qrels")]
    write(f"{name}-{lang}", *parts)


def quati():
    corpus, queries, qrels = [table(QUATI, f"{p}/test-00000-of-00001.parquet") for p in ("corpus", "queries", "qrels")]
    judged = {str(r["corpus-id"]) for r in qrels}
    keep = [r for r in corpus if str(pick(r, "_id", "id")) in judged]
    rest = [r for r in corpus if str(pick(r, "_id", "id")) not in judged]
    keep += random.Random(0).sample(rest, 5000 - len(keep))
    write("Quati", keep, queries, qrels)


def cosqa():
    write("CosQA", *[table(COSQA, f"{p}/test-00000-of-00001.parquet") for p in ("corpus", "queries", "qrels")])


with ThreadPoolExecutor(8) as pool:
    jobs = [pool.submit(nano, (lang, n)) for lang in NANO for n in ("NanoMSMARCO", "NanoNQ", "NanoSciFact")]
    jobs += [pool.submit(quati), pool.submit(cosqa)]
    for job in jobs:
        job.result()
