"""Compare the vectors of two arms text by text: cosine.py <arm> <arm>. 50 documents and questions, with the same prefixes."""
import argparse
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from embed_bench import HOME, SETS, Server, lines, save, unit  # noqa: E402

here = Path(__file__).resolve().parents[1]
args = argparse.Namespace(data=str(here / "logs/data"), logs=str(here / "logs"), results=str(here / "results"),
                          weights=str(HOME / ".cache/local-llms/embed-model-2026-12"))
rng, texts = random.Random(0), []
for group, names in SETS.items():
    for name in names:  # 5 documents and 1 question per set, and 2 more questions of CosQA
        texts += [("doc", d["text"]) for d in rng.sample(lines(Path(args.data) / name / "corpus.jsonl"), 5)]
        kind, count = ("code", 3) if group == "code" else ("query", 1)
        texts += [(kind, q["text"]) for q in rng.sample(lines(Path(args.data) / name / "queries.jsonl"), count)]
start, out, tokens = time.time(), [], []
for arm in sys.argv[1:3]:
    server = Server(arm, args)
    try:
        server.start()
        parts = [server.embed([server.model[k] + t for k, t in texts[i:i + 10]]) for i in range(0, len(texts), 10)]
        out.append(unit(np.concatenate([p[0] for p in parts])))
        tokens.append(sum(p[1] for p in parts))
    finally:
        server.stop()
cosine = (out[0] * out[1]).sum(axis=1)
save(args, "cosine", dict(arms=sys.argv[1:3], texts=len(texts), median=round(float(np.median(cosine)), 6),
                          minimum=round(float(cosine.min()), 6), tokens_of_each_arm=tokens, prompt_tokens=sum(tokens),
                          completion_tokens=0, wall_start=start, wall_end=time.time()))
