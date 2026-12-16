#!/usr/bin/env python3
"""Collect the flashnext-concurrency results and render the public report page.

collect() reads results/ (per-arm JSONL through summarize_parallel.summarize, the Claude Code pair runs
cc-*.json and the two stage verdict .env files) and returns a plain dict; render() turns that dict into the
self-contained HTML page (inline SVG charts, payload embedded as JSON); main() writes the page and the payload.

    python3 bench/flashnext-concurrency-2026-10/scripts/render_report.py \\
        [--results-dir DIR] [--out-html reports/qwen38-flashnext-concurrency.html] [--out-json results/report-data.json]
"""
from __future__ import annotations

import argparse
import datetime
import html
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Optional, Sequence, Union

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_charts import _baseline, _fmt, _scale, _svg, _text  # noqa: E402,F401
from summarize_parallel import _is_served, _read_jsonl, _stream_files, _ttft_s, summarize  # noqa: E402

CAMPAIGN = Path(__file__).resolve().parents[1]
RESULTS = CAMPAIGN / "results"
REPO = CAMPAIGN.parents[1]

RIG = "Mac Studio M4 Max 128 GB"
MODEL = "Dankpaws Swift 1.5 Qwen3.8 Flash-Next MLX 4.7 bpw"
SERVER = "mlx-serve 26.10.1"
DATES = ["2026-10-17", "2026-10-18"]
REFS: dict[Any, float] = {32768: 7.9, 131072: 8.6, 262144: 11.1, "262144_measured": 10.3}

RATIO_PASS = 1.5
RATIO_FAIL = 2.0
STALL_S = 60.0

# Wired peak memory in GB, keyed by (arm, ctx, tag). Server logs are gitignored, so summarize() cannot derive
# it; the values come from the "wired peak" column of the stage reports (the table repeats one value per
# stream, so one value per arm x ctx): results/etapa1-sintetica.md (tag e1), results/etapa1b-256k.md
# (tags e1b and e1d) and results/etapa1c-extras.md (tag e1c). The prefill-decode-share arms (ap3, ap5) have
# no wired-peak column in etapa1c-extras.md, so they are absent and report None.
WIRED_PEAK_GB: dict[tuple[str, Union[int, str], str], float] = {
    ("w1c1", 32768, "e1"): 96.0, ("w1c1a", 32768, "e1"): 96.9, ("w1c2", 32768, "e1"): 100.7,
    ("w1c2a", 32768, "e1"): 99.9, ("w1c1x2", 32768, "e1"): 100.1, ("w1c3a", 32768, "e1"): 101.4,
    ("w1c4", 32768, "e1"): 103.6, ("w1c4a", 32768, "e1"): 104.3,
    ("w1c1", 131072, "e1"): 110.5, ("w1c2", 131072, "e1"): 112.6, ("w1c2a", 131072, "e1"): 113.5,
    ("w1c1x2", 131072, "e1"): 113.5, ("w1c3a", 131072, "e1"): 114.7, ("w1c4", 131072, "e1"): 116.0,
    ("w1c4a", 131072, "e1"): 115.9,
    ("w1c1", 262144, "e1c"): 113.9, ("w1c2L", 262144, "e1d"): 115.0, ("w1c2m4", 262144, "e1b"): 113.3,
    ("w1c2q8", 262144, "e1b"): 113.7, ("w1c2m4q8", 262144, "e1d"): 107.7,
}

# code -> (public name, number of sessions). The ctx suffix is added for the arms whose name does not already
# carry the context size (every arm that ran at 32K or 128K, and w1c1 at 256K); the other 256K arms name it.
PUBLIC = {
    "w1c1": ("1 session", 1), "w1c1a": ("1 session + side requests", 1), "w1c2": ("2 sessions", 2),
    "w1c2a": ("2 sessions + side requests", 2), "w1c1x2": ("2 sessions, --max-concurrent 1", 2),
    "w1c3a": ("3 sessions + side requests", 3), "w1c4": ("4 sessions", 4),
    "w1c4a": ("4 sessions + side requests", 4),
    "w1c2ap3": ("2 sessions + side requests, prefill-decode-share 0.3", 2),
    "w1c2ap5": ("2 sessions + side requests, prefill-decode-share 0.5", 2),
    "w1c2L": ("256K + 32K sessions, 16 GB prompt cache", 2),
    "w1c2m4": ("2 × 256K, 4 GB prompt cache", 2), "w1c2q8": ("2 × 256K, 8-bit KV cache", 2),
    "w1c2m4q8": ("2 × 256K, 4 GB cache + 8-bit KV", 2),
}
CTX_SUFFIX = {"w1c1", "w1c1a", "w1c2", "w1c2a", "w1c1x2", "w1c3a", "w1c4", "w1c4a", "w1c2ap3", "w1c2ap5"}
CTX_LABEL = {32768: "32K", 131072: "128K", 262144: "256K"}
BASE = ("w1c1", "w1c1a", "w1c2", "w1c2a", "w1c1x2", "w1c3a", "w1c4", "w1c4a")

# (code, ctx key, tag, context argument for summarize)
CONFIGS: list[tuple[str, int, str, Union[int, str]]] = (
    [(c, ctx, "e1", ctx) for ctx in (32768, 131072) for c in BASE if (c, ctx) != ("w1c1a", 131072)]  # w1c1a never ran at 128K
    + [("w1c2ap3", 131072, "e1", 131072), ("w1c2ap5", 131072, "e1", 131072),
       ("w1c1", 262144, "e1c", 262144), ("w1c2L", 262144, "e1d", "all"),
       ("w1c2m4", 262144, "e1b", 262144), ("w1c2q8", 262144, "e1b", 262144),
       ("w1c2m4q8", 262144, "e1d", 262144)]
)
# Chart arms: n sessions with side requests (128K has no w1c1a run, so n=1 is w1c1; 256K: the solo control and the 4 GB cache pair).
CHART_ARMS = {32768: {1: "w1c1a", 2: "w1c2a", 3: "w1c3a", 4: "w1c4a"},
              131072: {1: "w1c1", 2: "w1c2a", 3: "w1c3a", 4: "w1c4a"},
              262144: {1: "w1c1", 2: "w1c2m4"}}


def _public_name(code: str, ctx: int) -> str:
    name = PUBLIC[code][0]
    return f"{name}, {CTX_LABEL[ctx]}" if code in CTX_SUFFIX else name


def _result(worst: Optional[float]) -> str:
    if worst is None:
        return "n/a"
    if worst <= RATIO_PASS:
        return "pass"
    return "warning" if worst <= RATIO_FAIL else "fail"


def _aux_over_60(results_dir: Path, code: str, tag: str, context: Union[int, str], ctx: int) -> int:
    name = f"{code}-{ctx}-{tag}-aux.jsonl"
    path = results_dir / name
    if not path.exists():
        return 0
    n = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            t = r.get("ttft_s") if r.get("ttft_s") is not None else r.get("total_s")
            if (t or 0) > STALL_S:
                n += 1
    return n


def _config(results_dir: Path, code: str, ctx: int, tag: str, context: Union[int, str]) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "code": code, "public_name": _public_name(code, ctx), "n": PUBLIC[code][1], "ctx": ctx, "aux": False,
        "tag": tag, "worst_ratio": None, "worst_stream": None, "decode_per_session": None,
        "decode_total": None, "aux_p50": None, "aux_p95": None, "aux_over_60": 0, "refused": 0,
        "needles": None, "needles_ok": None, "needles_per_stream": [], "cold_ttft_s": None,
        "wired_peak": None, "worst_turn_s": None, "result": "n/a",
    }
    s = summarize(results_dir, code, context, tag)
    streams = s["streams"]
    if not streams:
        return entry
    entry["n"] = len(streams)
    entry["wired_peak"] = WIRED_PEAK_GB.get((code, ctx, tag))
    turns = [st["t_turno_s"] for st in streams if st["t_turno_s"] is not None]
    entry["worst_turn_s"] = max(turns) if turns else None
    ratios = [(st["ratio"], st["stream"]) for st in streams if st["ratio"] is not None]
    if ratios:
        entry["worst_ratio"], entry["worst_stream"] = max(ratios)
    decodes = [st["decode_tps"] for st in streams if st["decode_tps"] is not None]
    if decodes:
        entry["decode_per_session"] = statistics.mean(decodes)
        entry["decode_total"] = len(streams) * entry["decode_per_session"]
    aux = s["aux"]
    if aux is not None:
        entry.update(aux=True, aux_p50=aux["p50"], aux_p95=aux["p95"],
                     aux_over_60=_aux_over_60(results_dir, code, tag, context, ctx))
    entry["refused"] = sum(st["http_errors"] for st in streams) + (aux["errors"] if aux else 0)
    good = sum(int(st["needles"].split("/")[0]) for st in streams)
    total = sum(int(st["needles"].split("/")[1]) for st in streams)
    entry["needles"] = f"{good}/{total}"
    entry["needles_ok"] = not any(st["needles_failed"] for st in streams)
    entry["needles_per_stream"] = [{"session": st["stream"], "needles": st["needles"], "ok": not st["needles_failed"]}
                                   for st in streams]
    entry["cold_ttft_s"] = _cold_ttft(results_dir, code, context, tag)
    entry["result"] = _result(entry["worst_ratio"])
    return entry


def _cold_ttft(results_dir: Path, code: str, context: Union[int, str], tag: str) -> Optional[float]:
    """Median first-token time of the served cold-start records, all sessions of the configuration pooled."""
    cold = [_ttft_s(r) for _, _, path in _stream_files(results_dir, code, context, tag)
            for r in _read_jsonl(path) if r.get("scenario") == "cold" and _is_served(r)]
    return statistics.median(cold) if cold else None


def _read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def _claude_code(results_dir: Path, prefix: str = "") -> dict[str, Any]:
    """Claude Code pair results; prefix "k" reads the Splash files (cc-kcc1r1-a.json)."""
    def wall(name: str) -> Optional[float]:
        p = results_dir / f"cc-{name}.json"
        return json.loads(p.read_text(encoding="utf-8"))["wall_s"] if p.exists() else None

    def reps(kind: str) -> list[int]:
        return sorted(int(p.name.split("r")[1].split("-")[0]) for p in results_dir.glob(f"cc-{kind}r*-a.json"))

    tasks: dict[str, Any] = {}
    for t in ("a", "b"):
        alone = [w for w in (wall(f"{prefix}cc1r{r}-{t}") for r in reps(f"{prefix}cc1")) if w is not None]
        together = [w for w in (wall(f"{prefix}cc2r{r}-{t}") for r in reps(f"{prefix}cc2")) if w is not None]
        tasks[t] = {"alone_mean": statistics.mean(alone) if alone else None,
                    "together_mean": statistics.mean(together) if together else None,
                    "together_reps": together}
    pairs = []
    for r in reps(f"{prefix}cc2"):
        a, b = wall(f"{prefix}cc2r{r}-a"), wall(f"{prefix}cc2r{r}-b")
        if a is not None and b is not None:
            pairs.append(max(a, b))
    means = [tasks[t]["alone_mean"] for t in ("a", "b")]
    return {"tasks": tasks, "serial_sum": sum(means) if None not in means else None,
            "pair_wall": statistics.mean(pairs) if pairs else None}


SPLASH_RESULTS = REPO / "bench" / "splash-concurrency-2026-10" / "results"
SPLASH_SERVER = "Splash 1.5.0"
SPLASH_MODEL = "ukisai Swift 1.5 Qwen3.8 Flash-Next GGUF IQ4_XS with the DFlash2 draft model"
SPLASH_MLX_SERVER = "mlx-serve 26.10.3"
SPLASH_STATUS = "Measured 2026-10-29."
# code -> (public name, sessions, solo reference code). k2c* run on Splash 1.5.0; w1zc* rerun the mlx-serve
# model on mlx-serve 26.10.3 the same day, as a same-day control.
SPLASH_PUBLIC: dict[str, tuple[str, int, str]] = {
    "k2c1": ("1 session", 1, "k2c1"), "k2c1a": ("1 session + side requests", 1, "k2c1"),
    "k2c2": ("2 sessions", 2, "k2c1"), "k2c2a": ("2 sessions + side requests", 2, "k2c1"),
    "k2c1x2": ("2 sessions, client queue (one request at a time)", 2, "k2c1"),
    "k2c3a": ("3 sessions + side requests", 3, "k2c1"), "k2c4": ("4 sessions", 4, "k2c1"),
    "k2c4a": ("4 sessions + side requests", 4, "k2c1"),
    "k2c2ad1": ("2 sessions + side requests, --decode-share 1.0", 2, "k2c1"),
    "k2c2ad0": ("2 sessions + side requests, --decode-share 0", 2, "k2c1"),
    "k2c2L": ("256K + 32K sessions", 2, "k2c1"), "k2c2LL": ("2 × 256K sessions", 2, "k2c1"),
    "k2c2Ls": ("2 × 256K sessions, --state-format bf16", 2, "k2c1"),
    "w1zc1": (f"1 session, {SPLASH_MLX_SERVER}", 1, "w1zc1"),
    "w1zc2a": (f"2 sessions + side requests, {SPLASH_MLX_SERVER}", 2, "w1zc1"),
}
SPLASH_CONFIGS: list[tuple[str, int]] = (
    [(c, 32768) for c in ("k2c1", "k2c1a", "k2c2", "k2c2a", "k2c1x2", "k2c3a", "k2c4", "k2c4a", "w1zc1", "w1zc2a")]
    + [(c, 131072) for c in ("k2c1", "k2c1a", "k2c2", "k2c2a", "k2c1x2", "k2c3a", "k2c4", "k2c4a", "k2c2ad1",
                             "k2c2ad0", "w1zc1", "w1zc2a")]
    + [(c, 262144) for c in ("k2c1", "k2c2L", "k2c2LL", "k2c2Ls")]
)
# k2c2L mixes a 256K and a 32K session; each stream takes the solo reference of its own band.
SPLASH_SUMMARY_CTX = {("k2c2L", 262144): "all"}
# Configurations whose numbers are not final, with the reason shown in place of the result.
SPLASH_PENDING: dict[tuple[str, int], str] = {}
GATE_TEXT = {"ratio>2.0": "slowdown above 2.0×", "needles": "recall miss", "no overlap": "sessions did not overlap",
             "stall>60s": "a request waited over 60 s", "http errors": "refused request", "no data": "no data"}


def _splash_config(results_dir: Path, code: str, ctx: int) -> dict[str, Any]:
    name, n, ref = SPLASH_PUBLIC[code]
    entry: dict[str, Any] = {"code": code, "public_name": name, "n": n, "ctx": ctx, "ref": ref,
                             "worst_ratio": None, "worst_turn_s": None, "decode_per_session": None, "gain": None,
                             "needles": None, "aux_p95": None, "aux_over_60": 0, "warm_ttft_tool_s": None,
                             "cold_ttft_s": None, "gates": [], "result": "n/a",
                             "pending": SPLASH_PENDING.get((code, ctx))}
    if entry["pending"]:
        return entry
    context = SPLASH_SUMMARY_CTX.get((code, ctx), ctx)
    s = summarize(results_dir, code, context, "e1", ref_arm=None if code == ref else ref)
    streams = s["streams"]
    if not streams:
        return entry
    turns = [st["t_turno_s"] for st in streams if st["t_turno_s"] is not None]
    ratios = [st["ratio"] for st in streams if st["ratio"] is not None]
    decodes = [st["decode_tps"] for st in streams if st["decode_tps"] is not None]
    warm = [st["warm_ttft_tool_s"] for st in streams if st.get("warm_ttft_tool_s") is not None]
    good = sum(int(st["needles"].split("/")[0]) for st in streams)
    total = sum(int(st["needles"].split("/")[1]) for st in streams)
    entry.update(
        worst_turn_s=max(turns) if turns else None,
        worst_ratio=(max(ratios) if ratios else None) if code != ref else 1.0,
        decode_per_session=statistics.mean(decodes) if decodes else None,
        # A queue generates one session at a time, so a sum of per-session speeds would count the same time twice.
        gain=None if code == "k2c1x2" else (s.get("throughput") or {}).get("gain"),
        needles=f"{good}/{total}", aux_p95=(s["aux"] or {}).get("p95"),
        aux_over_60=_aux_over_60(results_dir, code, "e1", context, ctx) if s["aux"] else 0,
        warm_ttft_tool_s=statistics.median(warm) if warm else None,
        cold_ttft_s=_cold_ttft(results_dir, code, context, "e1"),
        gates=[GATE_TEXT.get(g, g) for g in s["gates_failed"]],
    )
    v = s["verdict"]
    entry["result"] = "warning" if v.startswith("pass-with-warning") else "pass" if v.startswith("pass") else "fail"
    return entry


def collect_splash(results_dir: Path) -> Optional[dict[str, Any]]:
    """The Splash 1.5.0 campaign (bench/splash-concurrency-2026-10), or None when its results are absent."""
    results_dir = Path(results_dir)
    if not any(results_dir.glob("k2c1-*-e1-s1.jsonl")):
        return None
    return {"server": SPLASH_SERVER, "model": SPLASH_MODEL, "status": SPLASH_STATUS,
            "configs": [_splash_config(results_dir, code, ctx) for code, ctx in SPLASH_CONFIGS],
            "claude_code": _claude_code(results_dir, "k")}


# ---- Use scenarios: the page is organized by what a person waits for, per server, in seconds ----

# Experience bands (spec 2026-10-30): (good up to, acceptable up to); above the second value is poor.
EXP_BANDS: dict[str, tuple[float, float]] = {"ttft": (2.0, 5.0), "first_prompt": (30.0, 60.0), "side": (5.0, 60.0)}
# Higher is better: (good from, acceptable from); below the second value is poor.
EXP_BANDS_HIGH: dict[str, tuple[float, float]] = {"tps": (60.0, 30.0)}
SERVERS: list[dict[str, str]] = [
    {"key": "splash", "label": "Splash 1.5.0", "series": "s1",
     "weights": "ukisai Swift 1.5 Qwen3.8 Flash-Next GGUF IQ4_XS + DFlash2 draft"},
    {"key": "mlx", "label": "mlx-serve 26.10.3", "series": "s2",
     "weights": "Dankpaws Swift 1.5 Qwen3.8 Flash-Next MLX 4.7 bpw"},
]
LEGACY: dict[str, str] = {"key": "legacy", "label": "mlx-serve 26.10.1", "series": "s2",
                          "weights": "Dankpaws Swift 1.5 Qwen3.8 Flash-Next MLX 4.7 bpw"}
RECOMMENDED = "splash"
# Terminal-Bench 2.1 of the page weights: Swift 1.5 IQ4_XS on Splash (k2a, run on Splash 1.4.0) and Swift 1.5 MLX on
# mlx-serve 26.10.3 (w1z). stack-updates-2026-10/results/tbench-status.json holds the k3f (IQ1_M) run, other weights.
TBENCH_STATUS = [REPO / "bench" / "splash-longctx-2026-10" / "results" / "tbench-status-k2a.json",
                 REPO / "bench" / "stack-updates-2026-10" / "results" / "tbench-status-mlx.json"]
TBENCH_WEIGHTS = "swift 1.5"
CAMPAIGN_B_RESULTS = REPO / "bench" / "claude-code-concurrency-2026-11" / "results"
# December update: Splash 1.7.8 against 1.7.7, 1.5.0 and mlx-serve 26.10.3 on the same days (Claude Code 2.1.337).
SPLASH178_SUMMARY = REPO / "bench" / "splash178-parallel-2026-12" / "results" / "section9.json"
SPLASH178_DATES = ["2026-12-08", "2026-12-09"]
COVERAGE_SCENARIOS = ["One session, synthetic (32K / 128K / 256K)", "One Claude Code session",
                      "Two Claude Code sessions", "Two sessions, synthetic worst case", "Three and four sessions",
                      "Two 256K sessions", "Realistic Claude Code task (60–120K, 20–40 turns)",
                      "Claude Code with subagents", "Agent quality (Terminal-Bench)"]


def band(metric: str, value: Optional[float]) -> Optional[str]:
    """good / ok / poor for a value of one of the banded metrics; None without a value."""
    if value is None:
        return None
    if metric in EXP_BANDS_HIGH:
        good, ok = EXP_BANDS_HIGH[metric]
        return "good" if value >= good else "ok" if value >= ok else "poor"
    good, ok = EXP_BANDS[metric]
    return "good" if value <= good else "ok" if value <= ok else "poor"


def read_tbench_status(path: Path) -> Optional[dict[str, Any]]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and "done" in data else None


def read_claude_summary(directory: Optional[Path], key: str, generic: bool = True) -> Optional[dict[str, Any]]:
    """claude-summary-<key>.json, or claude-summary.json when `generic` (a single-server campaign directory).
    A directory that holds several servers must name the server in the file, so its summary is never
    published under the wrong column."""
    if directory is None:
        return None
    names = [f"claude-summary-{key}.json"] + (["claude-summary.json"] if generic else [])
    for name in names:
        p = Path(directory) / name
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return None


def _find_in(configs: Optional[list[dict]], code: str, ctx: int) -> Optional[dict]:
    return next((c for c in configs or [] if c["code"] == code and c["ctx"] == ctx), None)


def _g(c: Optional[dict], key: str) -> Any:
    return c.get(key) if c else None


def _tbench_key(tbench: Optional[dict]) -> Optional[str]:
    if not tbench:
        return None
    return "splash" if "splash" in str(tbench.get("server", "")).lower() else "mlx"


def read_tbench_statuses(paths: Union[Path, Sequence[Path], None]) -> dict[str, Optional[dict]]:
    """One Terminal-Bench status per server column. A status counts only when its weights are the page weights
    (Swift 1.5); a status without a weights field is accepted. The first matching status per server wins."""
    if paths is None:
        paths = []
    elif isinstance(paths, (str, Path)):
        paths = [paths]
    out: dict[str, Optional[dict]] = {"splash": None, "mlx": None}
    for path in paths:
        st = read_tbench_status(Path(path))
        if not st or (st.get("weights") is not None and TBENCH_WEIGHTS not in str(st["weights"]).lower()):
            continue
        key = _tbench_key(st)
        if out[key] is None:
            out[key] = st
    return out


def collect_scenarios(data: dict, claude: dict[str, Optional[dict]],
                      tbench: Optional[dict[str, Optional[dict]]]) -> dict[str, Any]:
    """Pure: the per-scenario, per-server payload the page sections read (see the spec's section list)."""
    tbench = tbench or {}
    sp = (data.get("splash") or {}).get("configs")
    lg = data["configs"]
    keys = ("splash", "mlx")

    def req(key: str, kind: str) -> Optional[dict]:
        return ((claude.get(key) or {}).get("requests") or {}).get(kind)

    def warm(key: str, kind: str) -> Optional[dict]:
        r = req(key, kind)
        return r.get("warm") if r else None

    def profiles(key: str) -> dict[str, dict]:
        return (claude.get(key) or {}).get("profiles") or {}

    solo = {"splash": _find_in(sp, "k2c1", 131072), "mlx": _find_in(sp, "w1zc1", 131072)}
    solo32 = {"splash": _find_in(sp, "k2c1", 32768), "mlx": _find_in(sp, "w1zc1", 32768)}
    pair = {"splash": _find_in(sp, "k2c2a", 131072), "mlx": _find_in(sp, "w1zc2a", 131072)}

    one: dict[str, Any] = {}
    for key in keys:
        w = warm(key, "alone")
        if w:
            ttft, src, lo, hi = w["ttft_p50"], "claude", w["tps_min"], w["tps_max"]
        else:
            ttft = _g(solo[key], "warm_ttft_tool_s")
            src = "synthetic" if ttft is not None else None
            decodes = [c["decode_per_session"] for c in (solo32[key], solo[key]) if _g(c, "decode_per_session")]
            lo, hi = (min(decodes), max(decodes)) if decodes else (None, None)
        a = req(key, "alone")
        one[key] = {"warm_ttft_s": ttft, "warm_ttft_source": src, "tps_lo": lo, "tps_hi": hi,
                    "first_prompt_s": a["first_prompt_ttft_s"] if a else None,
                    "cold_128k_s": _g(solo[key], "cold_ttft_s"),
                    "tasks": {p: {t: v["alone_s"].get(t) for t in v["tasks"]} for p, v in profiles(key).items()},
                    "tbench": tbench.get(key)}

    def variant(key: str, name: str) -> Optional[dict]:
        """The campaign-B variant block of a summary (subagents / decode_share), flattened for the page."""
        v = (claude.get(key) or {}).get(name)
        if not v:
            return None
        r = v.get("requests") or {}
        w = r.get("warm") or {}
        prof = v.get("profile") or {}
        return {"max_concurrent": r.get("max_concurrent"), "ttft_p50": w.get("ttft_p50"), "ttft_p90": w.get("ttft_p90"),
                "tps_p50": w.get("tps_p50"), "tps_min": w.get("tps_min"), "pair_wall_s": prof.get("pair_wall_s"),
                "time_saved": prof.get("time_saved"), "task_done": prof.get("task_done"),
                "parallel_agent_calls": v.get("parallel_agent_calls"), "subagents_spawned": v.get("subagents_spawned")}

    two: dict[str, Any] = {}
    for key in keys:
        wa, wp, rp = warm(key, "alone"), warm(key, "pair"), req(key, "pair")
        prof = profiles(key)
        saved = {p: v.get("time_saved") for p, v in prof.items()}
        main_profile = "realistic" if saved.get("realistic") is not None else "small"
        two[key] = {"ttft_alone_p50": _g(wa, "ttft_p50"), "ttft_pair_p50": _g(wp, "ttft_p50"),
                    "ttft_alone_p90": _g(wa, "ttft_p90"), "ttft_pair_p90": _g(wp, "ttft_p90"),
                    "tps_alone_p50": _g(wa, "tps_p50"), "tps_pair_p50": _g(wp, "tps_p50"),
                    "tps_alone_min": _g(wa, "tps_min"), "tps_pair_min": _g(wp, "tps_min"),
                    "tasks": {p: {t: {"alone_s": v["alone_s"].get(t), "pair_s": v["pair_s"].get(t)} for t in v["tasks"]}
                              for p, v in prof.items()},
                    "time_saved": saved.get(main_profile), "time_saved_by_profile": saved,
                    "side_p95_s": _g(pair[key], "aux_p95"), "max_concurrent": _g(rp, "max_concurrent"),
                    "new_tokens_p50": _g(rp, "new_tokens_p50"),
                    "subagents": variant(key, "subagents"), "decode_share": variant(key, "decode_share")}

    ad1 = _find_in(sp, "k2c2ad1", 131072)
    worst: dict[str, Any] = {}
    for key in keys:
        best = None
        if key == "splash" and ad1 and ad1.get("worst_turn_s") is not None:
            best = {"label": "--decode-share 1.0", "turn_s": ad1["worst_turn_s"],
                    "note": f"recall {ad1['needles']}" if ad1.get("needles") else ""}
        # The real Claude Code pair with the flag is a different metric (warm reply start of a realistic pair), so
        # it gets its own row next to the plain pair's p90 instead of replacing the synthetic worst turn.
        ds = two[key].get("decode_share")
        real = None
        if ds and ds.get("ttft_p90") is not None:
            real = {"ttft_p90": ds["ttft_p90"], "ttft_p90_plain": two[key]["ttft_pair_p90"], "time_saved": ds.get("time_saved")}
        worst[key] = {"turn_alone_s": _g(solo[key], "worst_turn_s"), "turn_pair_s": _g(pair[key], "worst_turn_s"),
                      "side_p95_s": _g(pair[key], "aux_p95"), "side_over_60": _g(pair[key], "aux_over_60"),
                      "gain": _g(pair[key], "gain"), "best_setting": best, "real_decode_share": real}

    def point(c: Optional[dict], legacy: bool) -> dict[str, Any]:
        return {"turn_s": _g(c, "worst_turn_s"), "side_p95_s": _g(c, "aux_p95"), "legacy": legacy}

    by_n = {"splash": {n: point(_find_in(sp, code, 131072), False) for n, code in SPLASH_CHART_ARMS.items()},
            "mlx": {1: point(solo["mlx"], False), 2: point(pair["mlx"], False),
                    3: point(_find_in(lg, "w1c3a", 131072), True), 4: point(_find_in(lg, "w1c4a", 131072), True)}}

    long_256k = {"splash": {"turn_s": _g(_find_in(sp, "k2c2LL", 262144), "worst_turn_s"),
                            "note": "no memory setting", "legacy": False},
                 "mlx": {"turn_s": _g(_find_in(lg, "w1c2m4", 262144), "worst_turn_s"),
                         "note": "4 GB prompt cache", "legacy": True}}

    def has(c: Optional[dict]) -> str:
        return "measured" if c and c.get("worst_turn_s") is not None else "missing"

    def has_profile(key: str, pair_too: bool) -> str:
        for v in profiles(key).values():
            if any(x is not None for x in v["alone_s"].values()) and \
               (not pair_too or any(x is not None for x in v["pair_s"].values())):
                return "measured"
        return "missing"

    def tb(key: str) -> str:
        st = tbench.get(key)
        if not st:
            return "missing"
        done, total = st.get("done"), st.get("total")
        return "measured" if st.get("score") is not None or (done is not None and total and done >= total) \
            else "running"

    cover_cells = [
        {"splash": has(solo["splash"]), "mlx": has(solo["mlx"]), "legacy": has(_find_in(lg, "w1c1", 131072))},
        {k: has_profile(k, False) for k in ("splash", "mlx", "legacy")},
        {k: has_profile(k, True) for k in ("splash", "mlx", "legacy")},
        {"splash": has(pair["splash"]), "mlx": has(pair["mlx"]), "legacy": has(_find_in(lg, "w1c2a", 131072))},
        {"splash": has(_find_in(sp, "k2c4a", 131072)), "mlx": "missing", "legacy": has(_find_in(lg, "w1c4a", 131072))},
        {"splash": has(_find_in(sp, "k2c2LL", 262144)), "mlx": "missing", "legacy": has(_find_in(lg, "w1c2m4", 262144))},
        {k: ("measured" if "realistic" in profiles(k) else "missing") for k in ("splash", "mlx", "legacy")},
        {k: ("measured" if (claude.get(k) or {}).get("subagents") else "missing") for k in ("splash", "mlx", "legacy")},
        {k: tb(k) for k in ("splash", "mlx", "legacy")},
    ]
    coverage = [{"scenario": s, "cells": c} for s, c in zip(COVERAGE_SCENARIOS, cover_cells)]

    rec = RECOMMENDED
    o, t = one[rec], two[rec]
    b1, bf = band("ttft", o["warm_ttft_s"]), band("first_prompt", o["first_prompt_s"])
    one_word = None if b1 is None else "Yes" if b1 == "good" and bf != "poor" else \
        "Yes, with waits" if b1 != "poor" else "No"
    b2 = band("ttft", t["ttft_pair_p50"])
    # "Yes" only when the pair keeps the good band and costs under 1.5x the alone wait; a bigger cost in the good
    # or acceptable band is "Yes, at a cost".
    cheap = t["ttft_alone_p50"] is not None and t["ttft_pair_p50"] is not None \
        and t["ttft_pair_p50"] <= 1.5 * t["ttft_alone_p50"]
    two_word = None if b2 is None else "Yes" if b2 == "good" and cheap and (t["time_saved"] or 0) >= 0 else \
        "Yes, at a cost" if b2 != "poor" else "No"
    n1 = by_n[rec][1]["turn_s"]
    slow = [by_n[rec][n]["turn_s"] / n1 for n in (3, 4) if n1 and by_n[rec][n]["turn_s"] is not None]
    many_word = None if not slow else "No" if max(slow) >= 2.0 else "Maybe"
    verdict = {"one": {"word": one_word, "ttft_s": o["warm_ttft_s"], "first_prompt_s": o["first_prompt_s"]},
               "two": {"word": two_word, "ttft_pair_p50": t["ttft_pair_p50"], "time_saved": t["time_saved"]},
               "many": {"word": many_word, "slow_lo": min(slow) if slow else None, "slow_hi": max(slow) if slow else None}}
    return {"one_session": one, "two_sessions": two, "worst_case": worst, "by_n": by_n, "long_256k": long_256k,
            "coverage": coverage, "verdict": verdict}


def collect(results_dir: Path, splash_dir: Optional[Path] = None, claude_dirs: Optional[dict[str, Path]] = None,
            tbench_status: Union[Path, Sequence[Path], None] = None,
            splash178: Optional[Path] = None) -> dict[str, Any]:
    """splash178: section9.json of bench/splash178-parallel-2026-12; None leaves the October page as it was."""
    results_dir = Path(results_dir)
    configs = [_config(results_dir, code, ctx, tag, context) for code, ctx, tag, context in CONFIGS]
    by_code = {(c["code"], c["ctx"]): c for c in configs}
    by_n: dict[str, dict[int, dict[int, float]]] = {"ratio": {}, "decode": {}}
    for ctx, arms in CHART_ARMS.items():
        for n, code in arms.items():
            c = by_code[(code, ctx)]
            if c["worst_ratio"] is not None:
                by_n["ratio"].setdefault(ctx, {})[n] = c["worst_ratio"]
            if c["decode_per_session"] is not None:
                by_n["decode"].setdefault(ctx, {})[n] = c["decode_per_session"]
    data = {
        "rig": RIG, "model": MODEL, "server": SERVER, "dates": list(DATES), "configs": configs, "by_n": by_n,
        "claude_code": _claude_code(results_dir),
        "verdicts": {"etapa1": _read_env(results_dir / "etapa1-verdict.env"),
                     "etapa1b": _read_env(results_dir / "etapa1b-verdict.env")},
        "refs": dict(REFS),
        "splash": collect_splash(splash_dir) if splash_dir is not None else None,
        "servers": [dict(s) for s in SERVERS], "legacy": dict(LEGACY), "recommended": RECOMMENDED,
    }
    dirs = claude_dirs or {}
    claude = {k: read_claude_summary(dirs.get(k), k, generic=dirs.get(k) != CAMPAIGN_B_RESULTS)
              for k in ("splash", "mlx", "legacy")}
    tbench = read_tbench_statuses(tbench_status)
    data["tbench"] = tbench
    data["scenarios"] = collect_scenarios(data, claude, tbench)
    data["splash178"] = (json.loads(Path(splash178).read_text(encoding="utf-8"))
                         if splash178 is not None and Path(splash178).exists() else None)
    return data


# ---- SVG chart builders (pure; colors via CSS variables --s1..--s4 so the page CSS themes them) ----

def _nice(v: float) -> float:
    """Round up to 1, 2, 2.5, 5 or 10 times a power of ten."""
    if v <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * mag:
            return m * mag
    return 10 * mag


def _bar(x: float, bw: float, base_y: float, plot_h: float, value: Optional[float], vmax: float,
         fill: str, tip: str, cls: str) -> list[str]:
    """One bar with its <title> and value text, or an "n/a" placeholder when value is None."""
    if value is None:
        return [_text(x + bw / 2, base_y - 4, "n/a", "na")]
    bh = _scale(value, vmax, plot_h)
    return [f'<rect class="{cls}" x="{x:.1f}" y="{base_y - bh:.1f}" width="{bw * 0.9:.1f}" '
            f'height="{bh:.1f}" fill="{fill}"><title>{html.escape(tip)}</title></rect>',
            _text(x + bw * 0.45, base_y - bh - 3, _fmt(value), "value")]


def svg_grouped_bars(groups: list[dict], series: list[str], ymax: float,
                     bands: Sequence[tuple[float, str]] = ()) -> str:
    w, h, left, top, bottom = 640, 320, 84, 20, 40
    plot_h, slot = h - top - bottom, (w - left - 10) / max(len(groups), 1)
    bw = slot * 0.8 / max(len(series), 1)
    base_y = top + plot_h
    body = [_baseline(left, w - 10, base_y)]
    for value, text in bands:
        y = base_y - _scale(value, ymax, plot_h)
        body.append(f'<line class="band" x1="{left}" y1="{y:.1f}" x2="{w - 10}" y2="{y:.1f}" '
                    f'stroke="currentColor" stroke-dasharray="4 3" opacity="0.6"/>')
        body.append(_text(left - 4, y + 4, text, anchor="end"))
    for gi, g in enumerate(groups):
        x0 = left + gi * slot + slot * 0.1
        body.append(_text(left + gi * slot + slot / 2, h - bottom + 16, g["label"]))
        for si, name in enumerate(series):
            v = g["values"].get(name)
            tip = f'{g["label"]} · {name}: {_fmt(v) if v is not None else "n/a"}'
            body += _bar(x0 + si * bw, bw, base_y, plot_h, v, ymax, f"var(--s{si % 4 + 1})", tip, f"s{si + 1}")
    return _svg(w, h, f'Grouped bars: {", ".join(series)} by {", ".join(g["label"] for g in groups)}', body)


def svg_dots(rows: list[dict]) -> str:
    w, left, right, row_h, top = 640, 140, 20, 32, 24
    h = top + row_h * len(rows) + 28
    xmax = _nice(max([60.0] + [r[k] for r in rows for k in ("p50", "p95", "max") if r.get(k) is not None]))

    def x_of(v: float) -> float:
        return left + _scale(v, xmax, w - left - right)

    x60 = x_of(60)
    body = [f'<line class="band" x1="{x60:.1f}" y1="{top - 8}" x2="{x60:.1f}" y2="{h - 24}" '
            f'stroke="currentColor" stroke-dasharray="4 3" opacity="0.6"/>',
            _text(x60, h - 10, "60 s")]
    for i, r in enumerate(rows):
        y = top + i * row_h + row_h / 2
        body.append(_text(left - 8, y + 4, r["label"], anchor="end"))
        body.append(f'<line class="track" x1="{left}" y1="{y:.1f}" x2="{w - right}" y2="{y:.1f}" '
                    f'stroke="currentColor" opacity="0.15"/>')
        p50, p95 = r.get("p50"), r.get("p95")
        if p50 is None and p95 is None:
            body.append(_text(left + 6, y + 4, "n/a", "na", "start"))
            continue
        if p50 is not None and p95 is not None:
            body.append(f'<line class="span" x1="{x_of(p50):.1f}" y1="{y:.1f}" x2="{x_of(p95):.1f}" y2="{y:.1f}" '
                        f'stroke="var(--s2)" stroke-width="2"/>')
        for cls, v, color in (("p50", p50, "var(--s1)"), ("p95", p95, "var(--s2)")):
            if v is None:
                # Label sits above the track, clear of the remaining dot's circle (r=5).
                other = p95 if cls == "p50" else p50
                body.append(_text(x_of(other), y - 10, f"{cls} n/a", "na"))
            else:
                body.append(f'<circle class="{cls}" cx="{x_of(v):.1f}" cy="{y:.1f}" r="5" fill="{color}">'
                            f'<title>{html.escape(r["label"])} · {cls}: {_fmt(v)} s</title></circle>')
    return _svg(w, h, f'p50 and p95 per line: {", ".join(r["label"] for r in rows)}', body)


def svg_paired_bars(pairs: list[dict]) -> str:
    w, h, left, top, bottom = 640, 300, 20, 24, 40
    plot_h, slot = h - top - bottom, (w - left - 10) / max(len(pairs), 1)
    vmax = _nice(max([0.0] + [p[k] for p in pairs for k in ("a", "b") if p.get(k) is not None]))
    bw = slot * 0.35
    base_y = top + plot_h
    body = [_baseline(left, w - 10, base_y)]
    for i, p in enumerate(pairs):
        x0 = left + i * slot + slot * 0.1
        body.append(_text(left + i * slot + slot / 2, h - bottom + 16, p["label"]))
        for j, (k, name) in enumerate((("a", p.get("a_label", "a")), ("b", p.get("b_label", "b")))):
            v = p.get(k)
            tip = p["label"] + f' · {name}: {_fmt(v) if v is not None else "n/a"}'
            body += _bar(x0 + j * bw, bw, base_y, plot_h, v, vmax, f"var(--s{j + 1})", tip, k)
    return _svg(w, h, f'Paired bars: {", ".join(p["label"] for p in pairs)}', body)


# ---- RENDER ----
# render(data) turns the collect() dict into the public page. Every measured number on the page is formatted
# here from `data`; the two facts collect() cannot derive (the Claude Code version and the external benchmark's
# gain) live in TEXT_FACTS with their source and travel in the payload too.

# ---- didactic illustrations (static SVG; colors only via --s1..--s4 and currentColor) ----

def _ibox(x: int, y: int, w: int, h: int, label: str, color: str, op: str = "0.35", dash: bool = False) -> str:
    d = ' stroke-dasharray="4 3"' if dash else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{color}" fill-opacity="{op}" '
            f'stroke="{color}"{d}/>'
            + (f'<text x="{x + w / 2:g}" y="{y + h / 2 + 4:g}" text-anchor="middle" font-size="12" '
               f'fill="currentColor">{html.escape(label)}</text>' if label else ""))


def _itext(x: float, y: float, s: str, anchor: str = "start", weight: str = "") -> str:
    wt = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{x:g}" y="{y:g}" text-anchor="{anchor}" font-size="12"{wt} '
            f'fill="currentColor">{html.escape(s)}</text>')


_TL = [
    _itext(10, 26, "One session alone", weight="600"),
    _ibox(10, 34, 320, 36, "prefill: the server reads the prompt", "var(--s2)"),
    _ibox(334, 34, 124, 36, "decode: one token", "var(--s1)"),
    _ibox(462, 34, 52, 36, "reply", "var(--s1)", "0.12"),
    _ibox(522, 34, 110, 36, "", "var(--s2)", "0.06", dash=True),
    _itext(577, 49, "prompt cache:", "middle"),
    _itext(577, 63, "already read", "middle"),
    _ibox(636, 34, 72, 36, "decode", "var(--s1)"),
    _itext(10, 112, "Two sessions together (the server shares generation between them)", weight="600"),
    _ibox(10, 122, 320, 34, "A prefill: the server reads the prompt", "var(--s2)"),
    _ibox(10, 160, 320, 34, "B prefill", "var(--s2)"),
    _ibox(334, 122, 72, 34, "A decode", "var(--s1)"),
    _ibox(410, 160, 72, 34, "B decode", "var(--s3)"),
    _ibox(486, 122, 72, 34, "A decode", "var(--s1)"),
    _ibox(562, 160, 72, 34, "B decode", "var(--s3)"),
    _ibox(638, 122, 52, 34, "A reply", "var(--s1)", "0.12"),
    _ibox(694, 160, 52, 34, "B reply", "var(--s3)", "0.12"),
    '<line x1="190" y1="228" x2="190" y2="202" stroke="var(--s4)" stroke-width="2"/>',
    '<path d="M184 208 L190 198 L196 208 Z" fill="var(--s4)"/>',
    _itext(200, 218, "arrives here"),
    _ibox(130, 228, 132, 26, "short side request", "var(--s4)"),
    '<line x1="262" y1="241" x2="330" y2="241" stroke="var(--s4)" stroke-width="2" stroke-dasharray="4 3"/>',
    _itext(296, 236, "waits here", "middle"),
    _ibox(334, 228, 52, 26, "reply", "var(--s4)", "0.12"),
    # legend
    '<rect x="10" y="272" width="14" height="14" rx="2" fill="var(--s2)" fill-opacity="0.35" stroke="var(--s2)"/>',
    _itext(30, 284, "prefill: reads the prompt"),
    '<rect x="205" y="272" width="14" height="14" rx="2" fill="var(--s1)" fill-opacity="0.35" stroke="var(--s1)"/>',
    _itext(225, 284, "decode: writes one token at a time"),
    '<rect x="480" y="272" width="14" height="14" rx="2" fill="none" stroke="currentColor" stroke-dasharray="3 2"/>',
    _itext(500, 284, "prompt cache: skips re-reading"),
]

ILLUSTRATION_TIMELINE = (
    '<svg viewBox="0 0 760 300" preserveAspectRatio="xMidYMid meet" role="img" '
    'aria-labelledby="illus-timeline-title" xmlns="http://www.w3.org/2000/svg" style="font-family:inherit">'
    '<title id="illus-timeline-title">Timeline of one session alone versus two sessions together: the server '
    'first reads each prompt (prefill), then writes tokens one at a time (decode), alternating between the two '
    'sessions; a short side request that arrives during a long prefill waits until it ends.</title>'
    + "".join(_TL) + '</svg>')

_BX, _BW = 150, 600
_BATCH = []
for _i, (_n, _lab) in enumerate([(1, "1 session"), (2, "2 sessions"),
                                 (3, "3 sessions"), (4, "4 sessions")]):
    _y = 16 + _i * 40
    _BATCH.append(_itext(10, _y + 18, _lab))
    _sw = (_BW - 4 * (_n - 1)) / _n
    for _k in range(_n):
        _BATCH.append(f'<rect x="{_BX + _k * (_sw + 4):.1f}" y="{_y}" width="{_sw:.1f}" height="28" rx="4" '
                      f'fill="var(--s{_k + 1})" fill-opacity="0.45" stroke="var(--s{_k + 1})"/>')

ILLUSTRATION_BATCH = (
    '<svg viewBox="0 0 760 220" preserveAspectRatio="xMidYMid meet" role="img" '
    'aria-labelledby="illus-batch-title" xmlns="http://www.w3.org/2000/svg" style="font-family:inherit">'
    '<title id="illus-batch-title">Schematic: one bar, the server’s generation budget, split into 1, 2, 3 and 4 equal '
    'slices, one slice per session: each session gets less.</title>'
    + "".join(_BATCH)
    + _itext(380, 200, "Schematic: one generation budget divided among the sessions; measured totals are in the chart below",
             "middle")
    + '</svg>')


TITLE = "Can one Mac Studio serve Claude Code?"
H1 = "Can one Mac Studio serve Claude Code? And two sessions at once?"
HATCH_DEFS = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
              '<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
              '<line x1="0" y1="0" x2="0" y2="6" stroke="currentColor" stroke-width="1.5" opacity="0.5"/>'
              '</pattern></defs></svg>')
GITHUB = "https://github.com/snagnever/macstudio-local-llm"
RUNBOOK_URL = f"{GITHUB}/blob/main/bench/flashnext-concurrency-2026-10/plan.md"
RESULTS_URL = f"{GITHUB}/tree/main/bench/flashnext-concurrency-2026-10/results"
SPLASH_RUNBOOK_URL = f"{GITHUB}/blob/main/bench/splash-concurrency-2026-10/plan.md"
SPLASH_RESULTS_URL = f"{GITHUB}/tree/main/bench/splash-concurrency-2026-10/results"
# Splash arms comparable with CHART_ARMS (n sessions with side requests).
SPLASH_CHART_ARMS = {1: "k2c1a", 2: "k2c2a", 3: "k2c3a", 4: "k2c4a"}
UPSTREAM = "https://github.com/ddalcu/mlx-serve"
DROWZEYS_URL = ("https://github.com/drowzeys/"
                "keys-Independent-Bench-MLX-Serve-26.9.7-dev-Qwen3.8-Flash-Next-4bit-8bit-mixed")

TEXT_FACTS: dict[str, Any] = {
    "claude_code_version": "2.1.292",  # etapa2-claude-code.md
    "drowzeys_short_prompt_gain": 1.4,  # summary.md, Notas (external benchmark, not measured here)
}

# Exact server message (etapa1-sintetica.md, N = 4 section; same text quoted in summary.md).
REFUSAL_QUOTE = ("prompt 125549 tokens needs ~6266MB at prefill chunk 512 (the narrowest width tried), "
                 "~5968MB available + ~13863MB the hot cache can give back (~17420MB resident, ~3556MB of it "
                 "pinned by this request's own prefix) — refused before prefill")
BOOT_LOG = "Concurrency: --max-concurrent=1, batched decode on"

# 256K configurations: (code, chart label, prompt cache in RAM, KV cache precision, sessions). Inputs, not results.
LONG_CTX = [("w1c2L", "16 GB cache", "16 GB", "full", "one 256K + one 32K"),
            ("w1c2m4", "4 GB cache", "4 GB", "full", "two 256K"),
            ("w1c2q8", "8-bit KV", "16 GB", "8-bit", "two 256K"),
            ("w1c2m4q8", "4 GB + 8-bit KV", "4 GB", "8-bit", "two 256K")]

# Side-request chart rows: (code, ctx, label).
SIDE_ROWS = [("w1c1a", 32768, "1 session, 32K"), ("w1c2a", 32768, "2 sessions, 32K"),
             ("w1c1x2", 32768, "2 (limit 1), 32K"), ("w1c3a", 32768, "3 sessions, 32K"),
             ("w1c4a", 32768, "4 sessions, 32K"), ("w1c2a", 131072, "2 sessions, 128K"),
             ("w1c1x2", 131072, "2 (limit 1), 128K"), ("w1c3a", 131072, "3 sessions, 128K"),
             ("w1c4a", 131072, "4 sessions, 128K"), ("w1c2L", 262144, "256K + 32K"),
             ("w1c2m4", 262144, "2×256K, 4 GB"), ("w1c2q8", 262144, "2×256K, 8-bit"),
             ("w1c2m4q8", 262144, "2×256K, 4GB+8bit")]

UPSTREAM_ROWS = [
    (f"{UPSTREAM}/pull/568", "PR #568", "PR", "merged, in 26.10.1",
     "Adds <code>--prefill-decode-share</code>: generation keeps a share of the time while another request "
     "reads its prompt; the waiting request gets its first token later by the same amount. Tested here at 0.3 "
     "and 0.5."),
    (f"{UPSTREAM}/pull/884", "PR #884", "PR", "merged 2026-10-17, not in a release",
     "Lets small requests in at prefill chunk boundaries, which is the fix for side requests stuck behind a "
     "long prompt. It excludes the <code>qwen4_exp</code> architecture (Flash-Next)."),
    (f"{UPSTREAM}/issues/528", "issue #528", "issue", "closed by PR #621",
     "Requests refused after the prompt cache was restored from the SSD: the restored part was billed "
     "again at admission. The closest match to the refusals seen here."),
    (f"{UPSTREAM}/pull/621", "PR #621", "PR", "merged, in 26.10.1",
     "The fix for #528: a restore from the SSD is credited, so a warm turn is not billed as a cold one. It "
     "is in the version tested here, so the refusals below are a different or remaining case."),
    (f"{UPSTREAM}/issues/567", "issue #567", "issue", "closed",
     "Batched generation is not batch-invariant: a request’s output can change with the request it shares "
     "a batch with."),
    (DROWZEYS_URL, "independent benchmark", "external benchmark", "external",
     "Same model on mlx-serve: about {gain}× total throughput with short prompts, and less than one "
     "session alone from 32K up."),
]

TERMS = [("arm (<code>braço</code>), e.g. <code>w1c2a</code>", "test configuration (short code in parentheses)"),
         ("<code>stream</code>", "session (one simulated agent session)"),
         ("<code>aux</code> (aux generator)", "short side request (a 1-second permission check)"),
         ("<code>T_turno</code>", "turn time"),
         ("ratio ÷ <code>w1</code>", "slowdown"),
         ("needles", "recall check"),
         ("daily driver", "the everyday server setup"),
         ("rig", "the test machine"),
         ("etapa 1 / 1b / 1c / 2", "sections named by subject"),
         ("gate / verdict", "pass rule / result"),
         ("wired peak", "peak memory held by the server"),
         ("hot cache / prefix cache", "prompt cache")]

BANDS = [(RATIO_PASS, f"pass ≤ {RATIO_PASS:.1f}"), (RATIO_FAIL, f"fail > {RATIO_FAIL:.1f}")]
BAND_NOTE = (f"Dashed lines: at or below {RATIO_PASS:.1f}× passes; between {RATIO_PASS:.1f}× and "
             f"{RATIO_FAIL:.1f}× is a warning (passes); above {RATIO_FAIL:.1f}× fails.")

RESULT_TEXT = {"pass": "pass", "warning": "pass with a warning", "fail": "fail", "n/a": "n/a"}


def _e(s: Any) -> str:
    return html.escape(str(s), quote=True)


def _num(v: Optional[float], fmt: str = "{:.1f}", unit: str = "") -> str:
    return "n/a" if v is None else fmt.format(v) + unit


def _x(v: Optional[float]) -> str:
    return _num(v, "{:.2f}", "×")


def _sec(v: Optional[float]) -> str:
    return _num(v, "{:.1f}", " s")


def _find(data: dict, code: str, ctx: int) -> Optional[dict]:
    return next((c for c in data["configs"] if c["code"] == code and c["ctx"] == ctx), None)


def _get(c: Optional[dict], key: str) -> Any:
    return None if c is None else c.get(key)


def _by_n(data: dict, kind: str, ctx: int, n: int) -> Optional[float]:
    table = data.get("by_n", {}).get(kind, {})
    row = table.get(ctx, table.get(str(ctx), {}))
    return row.get(n, row.get(str(n)))


def _has_data(c: Optional[dict]) -> bool:
    return c is not None and c.get("needles") is not None


def _verdict(c: Optional[dict]) -> str:
    """The page result: the pass rule on the worst slowdown, then fail on any refusal or recall miss."""
    if not _has_data(c) or c["result"] == "n/a":
        return "n/a"
    if c["refused"] or c["needles_ok"] is False:
        return "fail"
    return c["result"]


def _ctx_label(c: dict) -> str:
    if c["code"] == "w1c2L" or c["ctx"] == "all":
        return "256K + 32K"
    return CTX_LABEL.get(c["ctx"], str(c["ctx"]))


def _recall(c: Optional[dict]) -> str:
    if not _has_data(c):
        return "n/a"
    return c["needles"] + ("" if c["needles_ok"] else " (miss)")


def _recall_per_session(c: Optional[dict]) -> str:
    per = _get(c, "needles_per_stream") or []
    if not per:
        return "n/a"
    return "<br>".join(f"session {s['session'].lstrip('s')}: {_e(s['needles'])}" + ("" if s["ok"] else " (miss)")
                       for s in per)


def _span(vals: list[Optional[float]], fmt) -> str:
    v = [x for x in vals if x is not None]
    if not v:
        return "n/a"
    lo, hi = fmt(min(v)), fmt(max(v))
    return lo if lo == hi else f"{lo}–{hi}"


def _legend(items: list[tuple[str, str]]) -> str:
    return ('<div class="legend">' + "".join(
        f'<span class="chip"><span class="sw" style="background:{c}"></span>{_e(t)}</span>' for c, t in items)
        + "</div>")


def _table(head: list[str], rows: list[list[str]], cls: str = "", row_attrs: Optional[list[str]] = None) -> str:
    """head and rows are HTML fragments (already escaped)."""
    attrs = row_attrs or [""] * len(rows)
    c = f' class="{cls}"' if cls else ""
    return (f'<div class="tbl-scroll"><table{c}><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
            + "</tr></thead><tbody>"
            + "".join(f"<tr{a}>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for a, r in zip(attrs, rows))
            + "</tbody></table></div>")


def _section(sid: str, title: str, body: str, cls: str = "block") -> str:
    return f'<section class="{cls}" id="{sid}"><h2 class="sec">{title}</h2>{body}</section>'


def _panel(chart: str, caption: str = "") -> str:
    cap = f'<p class="p-interp">{caption}</p>' if caption else ""
    return f'<div class="panel"><div class="chart">{chart}</div>{cap}</div>'


# ---- sections ----

def _hero(data: dict) -> str:
    n_max = 0
    for n in range(1, 5):
        vals = [_by_n(data, "ratio", ctx, n) for ctx in (32768, 131072)]
        if None in vals or max(vals) > RATIO_FAIL:
            break
        n_max = n
    two_by_ctx = {ctx: _get(_find(data, "w1c2a", ctx), "worst_ratio") for ctx in (32768, 131072)}
    two = [v for v in two_by_ctx.values() if v is not None]
    cc = data["claude_code"]
    serial, pair = cc.get("serial_sum"), cc.get("pair_wall")
    saved = None if serial is None or pair is None else max(0.0, serial - pair)
    later = None if serial is None or pair is None else (pair / serial - 1) * 100
    dates = " and ".join(data["dates"])
    tiles = [
        ("Maximum that passes", f"{n_max} sessions" if n_max else "n/a",
         f"Two sessions pass the rule with a warning: worst slowdown {_x(two_by_ctx[32768])} at 32K "
         f"and {_x(two_by_ctx[131072])} at 128K. Three and four sessions fail."),
        ("Each session", f"~{round(statistics.mean(two)):.0f}× slower" if two else "n/a",
         "When two sessions share the server, each turn takes about twice as long as it does alone."),
        ("Time saved", f"{saved:.0f} s saved" if saved is not None else "n/a",
         f"Two real Claude Code sessions together finished in {_sec(pair)} on average; the same two tasks "
         f"one after the other took {_sec(serial)}. Together is {_num(later, '{:.0f}', '%')} later."),
    ]
    tiles_html = "".join(f'<div class="tile"><p class="t-lab">{_e(a)}</p><p class="t-big">{_e(b)}</p>'
                         f'<p class="t-sub">{_e(c)}</p></div>' for a, b, c in tiles)
    lead = (f"We ran several agent sessions at once against one local server: the {_e(data['model'])} model "
            f"on {_e(data['server'])}, on the test machine ({_e(data['rig'])}), on {_e(dates)}. "
            "Two sessions work and stay within the pass rule, but each turn takes about twice as long, so "
            "two tasks run together finish no sooner than the same tasks one after the other.")
    if data.get("splash"):
        lead += (f' <a href="#splash">Update: the same tests on {_e(data["splash"]["server"])}</a> '
                 "— two real Claude Code sessions now finish sooner together than one after the other.")
    return (f'<section class="hero" id="hero"><p class="hero-lead">{lead}</p>'
            f'<div class="tiles">{tiles_html}</div></section>')


def _sp(data: dict, code: str, ctx: int) -> Optional[dict]:
    sp = data.get("splash") or {}
    return next((c for c in sp.get("configs", []) if c["code"] == code and c["ctx"] == ctx), None)


def _splash(data: dict) -> str:
    sp = data.get("splash")
    if not sp:
        return ""

    def g(code, ctx, key):
        return _get(_sp(data, code, ctx), key)

    charts, cmp_rows = [], []
    for ctx in (32768, 131072):
        groups = []
        for n in range(1, 5):
            mlx = _by_n(data, "ratio", ctx, n)
            spl = g(SPLASH_CHART_ARMS[n], ctx, "worst_ratio")
            groups.append({"label": f"{n} session{'s' if n > 1 else ''}",
                           "values": {data["server"]: mlx, sp["server"]: spl}})
            mlx_turn = None if mlx is None else mlx * data["refs"][ctx]
            ran = _sp(data, SPLASH_CHART_ARMS[n], ctx) is not None
            cmp_rows.append([f"{n}", CTX_LABEL[ctx], _sec(mlx_turn), _x(mlx)] + (
                [_sec(g(SPLASH_CHART_ARMS[n], ctx, "worst_turn_s")), _x(g(SPLASH_CHART_ARMS[n], ctx, "worst_ratio")),
                 _x(g(SPLASH_CHART_ARMS[n], ctx, "gain"))] if ran else ["not run"] * 3))
        charts.append(_panel(svg_grouped_bars(groups, [data["server"], sp["server"]], 4.5, bands=BANDS),
                             f"{CTX_LABEL[ctx]}: worst slowdown with side requests, each server against its own "
                             "single session. " + _e(BAND_NOTE)))
    rows = []
    for c in sp["configs"]:
        why = c["pending"] or (", ".join(c["gates"]) if c["result"] == "fail" else "")
        rows.append([_e(c["public_name"]), CTX_LABEL[c["ctx"]], _sec(c["worst_turn_s"]), _x(c["worst_ratio"]),
                     _num(c["decode_per_session"]), _x(c["gain"]), _e(c["needles"] or "n/a"), _sec(c["aux_p95"]),
                     RESULT_TEXT[c["result"]] + (f" ({_e(why)})" if why else "")])
    solo = {ctx: g("k2c1", ctx, "worst_turn_s") for ctx in (32768, 131072)}
    mlx_solo = {ctx: g("w1zc1", ctx, "worst_turn_s") for ctx in (32768, 131072)}
    two = [g(code, ctx, "worst_ratio") for code in ("k2c2", "k2c2a") for ctx in (32768, 131072)]
    two_gain = {ctx: [g(code, ctx, "gain") for code in ("k2c2", "k2c2a")] for ctx in (32768, 131072)}
    m4 = _get(_find(data, "w1c2m4", 262144), "worst_ratio")
    m4_turn = None if m4 is None else m4 * data["refs"][262144]
    cc_m, cc_s = data["claude_code"], sp.get("claude_code") or {}

    def cc_row(cc, server):
        t = cc.get("tasks", {})
        per = [r / t[k]["alone_mean"] for k in t if t[k].get("alone_mean") for r in t[k].get("together_reps", [])]
        serial, pair = cc.get("serial_sum"), cc.get("pair_wall")
        return [_e(server), _sec(t.get("a", {}).get("alone_mean")), _sec(t.get("b", {}).get("alone_mean")),
                _span(per, _x), _sec(pair), _sec(serial),
                _num(None if not serial or pair is None else pair / serial, "{:.2f}")]
    cc_per = [r / t["alone_mean"] for t in cc_s.get("tasks", {}).values() if t.get("alone_mean")
              for r in t.get("together_reps", [])]
    cc_gain = (None if not cc_s.get("serial_sum") or cc_s.get("pair_wall") is None
               else (1 - cc_s["pair_wall"] / cc_s["serial_sum"]) * 100)
    items = [
        f"With real Claude Code sessions, Splash wins. Each task alone takes "
        f"{_sec(_get(cc_s.get('tasks', {}).get('a'), 'alone_mean'))} and "
        f"{_sec(_get(cc_s.get('tasks', {}).get('b'), 'alone_mean'))}; two sessions together take {_span(cc_per, _x)} "
        f"their time alone, and the pair finishes {_num(cc_gain, '{:.0f}', '%')} sooner than the two tasks one "
        "after the other. Claude Code prompts are almost all cached, so each turn reads few new tokens and the "
        "batch has little prompt reading to wait for.",
        f"One session is faster on Splash: {_sec(solo[32768])} per turn at 32K and {_sec(solo[131072])} at 128K, "
        f"against {_sec(mlx_solo[32768])} and {_sec(mlx_solo[131072])} on {SPLASH_MLX_SERVER} the same day.",
        f"Two sessions are also about 2× slower on Splash: worst slowdown {_span(two, _x)}, so they fail the "
        f"rule. Total generation is {_span(two_gain[32768], _x)} one session alone at 32K and "
        f"{_span(two_gain[131072], _x)} at 128K: the batch does not add speed.",
        f"A client queue that sends one request at a time does as well at 128K: worst turn "
        f"{_sec(g('k2c1x2', 131072, 'worst_turn_s'))}, against {_sec(g('k2c2', 131072, 'worst_turn_s'))} for "
        f"two sessions batched. At 32K the batch wins: {_sec(g('k2c2', 32768, 'worst_turn_s'))} against "
        f"{_sec(g('k2c1x2', 32768, 'worst_turn_s'))} for the queue.",
        f"<code>--decode-share 1.0</code> is the only two-session setting under 2.0× at 128K: "
        f"{_x(g('k2c2ad1', 131072, 'worst_ratio'))}, total generation {_x(g('k2c2ad1', 131072, 'gain'))} one "
        f"session alone. It still missed one recall check. <code>--decode-share 0</code> starves one session "
        f"({_x(g('k2c2ad0', 131072, 'worst_ratio'))}).",
        f"Same-day control on {SPLASH_MLX_SERVER}: two sessions with side requests "
        f"{_x(g('w1zc2a', 32768, 'worst_ratio'))} at 32K and {_x(g('w1zc2a', 131072, 'worst_ratio'))} at 128K, "
        f"with total generation {_x(g('w1zc2a', 32768, 'gain'))} and {_x(g('w1zc2a', 131072, 'gain'))}. Its "
        f"worst turn at 128K ({_sec(g('w1zc2a', 131072, 'worst_turn_s'))}) equals Splash’s "
        f"({_sec(g('k2c2a', 131072, 'worst_turn_s'))}), because Splash starts from a faster single session.",
        f"Two 256K sessions fit on Splash with no memory setting: worst turn "
        f"{_sec(g('k2c2LL', 262144, 'worst_turn_s'))} ({_x(g('k2c2LL', 262144, 'worst_ratio'))}), total generation "
        f"{_x(g('k2c2LL', 262144, 'gain'))}, recall {_e(g('k2c2LL', 262144, 'needles') or 'n/a')}. It fails only "
        "because a cold 256K prompt takes about 12 minutes to read and the other session waits. "
        f"{_e(data['server'])} needed the prompt cache cut to 4 GB, and its worst turn was {_sec(m4_turn)}. "
        f"With one 256K and one 32K session, the short session waits: {_sec(g('k2c2L', 262144, 'worst_turn_s'))} "
        f"({_x(g('k2c2L', 262144, 'worst_ratio'))}). <code>--state-format bf16</code> stores each saved session "
        "state at half size (59 MiB instead of 113 MiB). Peak memory does not change, and the run also fails "
        f"only on the cold-prompt wait: worst turn {_sec(g('k2c2Ls', 262144, 'worst_turn_s'))} "
        f"({_x(g('k2c2Ls', 262144, 'worst_ratio'))}), recall {_e(g('k2c2Ls', 262144, 'needles') or 'n/a')}.",
        f"Four sessions at 128K work on Splash but are slow: worst turn {_sec(g('k2c4', 131072, 'worst_turn_s'))} "
        f"({_x(g('k2c4', 131072, 'worst_ratio'))}), and {_sec(g('k2c4a', 131072, 'worst_turn_s'))} "
        f"({_x(g('k2c4a', 131072, 'worst_ratio'))}) with side requests, with recall misses in both. Total generation "
        f"is {_x(g('k2c4a', 131072, 'gain'))} one session alone. In the same test {_e(data['server'])} reached "
        f"{_x(_get(_find(data, 'w1c4a', 131072), 'worst_ratio'))} and refused requests.",
    ]
    body = (
        f'<p class="callout">{_e(sp["status"])}</p>'
        f'<p class="s-note">We repeated the 32K, 128K and 256K tests and the Claude Code pair on {_e(sp["server"])} (released 2026-10-28), '
        f'with the {_e(sp["model"])}. Splash batches the generation of several sessions in one step and reads '
        'prompts one at a time. The same rules apply: slowdown is each session against one session alone on '
        'the same server, 3 runs per configuration.</p>'
        + _legend([("var(--s1)", data["server"]), ("var(--s2)", sp["server"])]) + "".join(charts)
        + _table(["Sessions", "Context", f"{_e(data['server'])} worst turn", "slowdown",
                  f"{_e(sp['server'])} worst turn", "slowdown", "total generation ÷ one session"], cmp_rows, "cmp")
        + '<ol class="learned">' + "".join(f"<li>{i}</li>" for i in items) + "</ol>"
        + _table(["Two Claude Code sessions", "Task A alone", "Task B alone", "Each session together ÷ alone",
                  "Pair (both done)", "Tasks one after the other", "Pair ÷ one after the other"],
                 [cc_row(cc_m, data["server"]), cc_row(cc_s, sp["server"])], "cc")
        + '<details><summary>All Splash test configurations</summary>'
        '<p class="s-note">Total generation is the sum of the sessions’ generation speeds ÷ one session alone. '
        '“Sessions did not overlap” fails a run whose sessions never generated at the same time; Splash reads '
        'one prompt at a time, so at 128K the two sessions alternate more than they overlap.</p>'
        + _table(["Configuration", "Context", "Worst turn", "Worst slowdown", "Generation per session, tokens/s",
                  "Total generation ÷ one", "Recall", "Side-request p95", "Result"], rows, "all")
        + f'<p class="s-note">Runbook: <a href="{SPLASH_RUNBOOK_URL}">plan.md</a>. Results: '
        f'<a href="{SPLASH_RESULTS_URL}">results/</a>.</p></details>')
    return _section("splash", f"Update: the same tests on {_e(sp['server'])}", body, "block card")


def _how(data: dict) -> str:
    refs = data["refs"]
    body = (
        '<div class="two-col"><div class="illus">' + ILLUSTRATION_TIMELINE + '</div><div>'
        '<p class="s-note">Each <b>session</b> replays a coding agent’s conversation at a fixed context size. '
        'It starts cold: the server reads the whole prompt once (<b>prefill</b>, reading the prompt before the '
        'first token). Then come warm turns that add a tool result to a prompt the server already holds in its '
        '<b>prompt cache</b> and ask for a 512-token reply (<b>decode</b>, generating the reply token by '
        'token).</p>'
        '<p class="s-note">The <b>turn time</b> is the time from sending a tool result to receiving the full '
        'reply. The <b>slowdown</b> is a session’s turn time divided by the same session alone: '
        f'{_sec(refs.get(32768))} at 32K, {_sec(refs.get(131072))} at 128K and {_sec(refs.get(262144))} at '
        '256K.</p>'
        '<p class="s-note">A <b>test configuration</b> is a number of sessions × a context size × with or '
        'without <b>short side requests</b>: one-second permission checks, like an agent asking “may I run '
        'this?”, sent while the sessions work. Each configuration ran 3 times unless noted.</p>'
        f'<p class="s-note"><b>Pass rule:</b> worst slowdown ≤ {RATIO_PASS:.1f}× passes; '
        f'{RATIO_PASS:.1f}–{RATIO_FAIL:.1f}× passes with a warning; above {RATIO_FAIL:.1f}× fails. The slowest '
        'session decides. A configuration also fails if the server refuses a request or a session misses more '
        '<b>recall checks</b> (a fact planted in the prompt that the reply must find) than its rule allows: '
        'at least 11 of every 13 answered checks (85%) per session at 256K; none missed at 32K and 128K (a '
        'reply cut off at its length limit does not count); none missed with the 8-bit KV cache. Recall counts only answered requests.</p>'
        '</div></div>')
    return _section("how-it-works", "How the test works", body)


def _glossary() -> str:
    terms = [("Session", "One simulated agent working through its conversation."),
             ("Turn time", "Seconds from sending a tool result to receiving the full reply."),
             ("Slowdown", "Turn time ÷ the same session’s turn time when it runs alone."),
             ("Context size", "How long the conversation is: 32K, 128K or 256K tokens."),
             ("Prefill", "The server reading the prompt before it writes the first token."),
             ("Decode", "The server writing the reply, one token at a time.")]
    dl = "".join(f"<div><dt>{_e(t)}</dt><dd>{_e(d)}</dd></div>" for t, d in terms)
    return _section("glossary", "Six words used below", f'<dl class="gloss">{dl}</dl>', "block card")


def _sessions(data: dict) -> str:
    groups = [{"label": f"{n} session{'s' if n > 1 else ''}",
               "values": {"32K": _by_n(data, "ratio", 32768, n), "128K": _by_n(data, "ratio", 131072, n)}}
              for n in range(1, 5)]
    chart = svg_grouped_bars(groups, ["32K", "128K"], 4.5, bands=BANDS)
    plain = {(code, ctx): _x(_get(_find(data, code, ctx), "worst_ratio"))
             for code in ("w1c2", "w1c4") for ctx in (32768, 131072)}
    note = (f"Worst slowdown per configuration, with short side requests running. One session at 128K is the "
            f"session alone. Without side requests: 2 sessions {plain[('w1c2', 32768)]} at 32K and "
            f"{plain[('w1c2', 131072)]} at 128K; 4 sessions {plain[('w1c4', 32768)]} and "
            f"{plain[('w1c4', 131072)]}.")
    body = (f'<p class="s-note">{_e(BAND_NOTE)}</p>'
            + _legend([("var(--s1)", "32K"), ("var(--s2)", "128K")]) + _panel(chart, _e(note)))
    return _section("sessions", "More sessions, slower turns", body)


def _throughput(data: dict) -> str:
    groups = [{"label": f"{n} session{'s' if n > 1 else ''}",
               "values": {"32K": _by_n(data, "decode", 32768, n), "128K": _by_n(data, "decode", 131072, n)}}
              for n in range(1, 5)]
    vals = [v for g in groups for v in g["values"].values() if v is not None]
    chart = svg_grouped_bars(groups, ["32K", "128K"], _nice(max(vals) * 1.1) if vals else 100.0)
    rows, gains = [], {}
    for n in range(1, 5):
        r = [str(n)]
        for ctx in (32768, 131072):
            per = _by_n(data, "decode", ctx, n)
            r += [_num(per), _num(None if per is None else per * n)]
        rows.append(r)
    for ctx in (32768, 131072):
        alone = _by_n(data, "decode", ctx, 1)
        totals = [_by_n(data, "decode", ctx, n) for n in range(2, 5)]
        totals = [t * n for t, n in zip(totals, range(2, 5)) if t is not None]
        gains[ctx] = (max(totals) / alone) if totals and alone else None
    table = _table(["Sessions", "32K per session", "32K total", "128K per session", "128K total"], rows)
    gain = TEXT_FACTS["drowzeys_short_prompt_gain"]
    body = (
        '<div class="illus">' + ILLUSTRATION_BATCH + '</div>'
        '<p class="s-note">The server already batches the sessions’ generation: it writes one token for each '
        'session in the same step. On this model that step gets slower as sessions are added, so the total '
        'grows little. Going from 1 to 4 sessions, the best total grows at most '
        f'{_num(gains[32768], "{:.2f}", "×")} the speed of one session alone at 32K and '
        f'{_num(gains[131072], "{:.2f}", "×")} at 128K, while each session slows down by more.</p>'
        + _legend([("var(--s1)", "32K"), ("var(--s2)", "128K")])
        + _panel(chart, "Generation speed per session, tokens per second (average over the sessions in the run).")
        + table
        + '<p class="s-note">In the 2-session runs the first session started before the second and ran some '
        'turns alone, which lifts the 2-session average. An '
        f'<a href="{DROWZEYS_URL}">independent benchmark</a> of the same model agrees from 128K up: about '
        f'{gain}× total throughput with short prompts, but no gain over one session alone at long contexts.</p>')
    return _section("throughput", "Why two sessions do not add up", body)


def _side_requests(data: dict) -> str:
    rows, table = [], []
    for code, ctx, label in SIDE_ROWS:
        c = _find(data, code, ctx)
        rows.append({"label": label, "p50": _get(c, "aux_p50"), "p95": _get(c, "aux_p95"), "max": None})
        table.append([_e(label), _sec(_get(c, "aux_p50")), _sec(_get(c, "aux_p95")),
                      str(c["aux_over_60"]) if _has_data(c) else "n/a"])
    cold = {ctx: _get(_find(data, "w1c1", ctx), "cold_ttft_s") for ctx in (131072, 262144)}
    long_p95 = [_get(_find(data, code, ctx), "aux_p95") for code, ctx, _ in SIDE_ROWS if ctx != 32768]
    short_p95 = [_get(_find(data, code, ctx), "aux_p95") for code, ctx, _ in SIDE_ROWS if ctx == 32768]
    body = (
        '<p class="s-note">A side request takes about a second when the server is free. When it arrives while '
        'another session is reading a long prompt, it waits for that read to finish: a cold 128K prompt takes '
        f'about {_num(cold[131072], "{:.0f}", " s")} to read and a 256K one about '
        f'{_num(cold[262144], "{:.0f}", " s")} (one session alone, median). At 32K the slowest '
        f'side requests (95th percentile) took {_span(short_p95, _sec)}; at 128K and 256K, '
        f'{_span(long_p95, _sec)}.</p>'
        + _legend([("var(--s1)", "median (p50)"), ("var(--s2)", "95th percentile (p95)")])
        + _panel(svg_dots(rows), "Side-request response time, seconds. The dashed line marks 60 s. "
                 "“limit 1” runs the two sessions with <code>--max-concurrent 1</code>: the wait is the same, "
                 "so the flag does not cause it.")
        + _table(["Configuration", "p50", "p95", "Over 60 s"], table)
        + f'<p class="s-note">Upstream, <a href="{UPSTREAM}/pull/884">PR #884</a> lets small requests in '
        'between prefill chunks, but it excludes this model’s architecture and is not in a release yet.</p>')
    return _section("side-requests", "Short side requests wait for long prompts", body)


def _max_concurrent(data: dict) -> str:
    cols = [(ctx, code) for ctx in (32768, 131072) for code in ("w1c1x2", "w1c2a")]
    cfg = {k: _find(data, k[1], k[0]) for k in cols}
    head = ["Two sessions + side requests"] + [
        f"{CTX_LABEL[ctx]}, <code>--max-concurrent {1 if code == 'w1c1x2' else 2}</code>" for ctx, code in cols]
    metrics = [("Worst slowdown", lambda c: _x(_get(c, "worst_ratio"))),
               ("Generation per session, tokens/s", lambda c: _num(_get(c, "decode_per_session"))),
               ("Side-request p95", lambda c: _sec(_get(c, "aux_p95"))),
               ("Side requests over 60 s", lambda c: str(c["aux_over_60"]) if _has_data(c) else "n/a"),
               ("Peak memory held by the server", lambda c: _num(_get(c, "wired_peak"), unit=" GB"))]
    rows = [[m] + [f(cfg[k]) for k in cols] for m, f in metrics]
    body = (
        '<p class="s-note"><code>--max-concurrent</code> sets how many requests the server runs at once. On '
        f'{_e(data["server"])} the default is 1, yet the boot log already says <code>{_e(BOOT_LOG)}</code>: '
        'two sessions share generation either way. The flag is not a queue, and setting it to 2 changes '
        'nothing measurable. At 128K the side-request p95 is higher with the flag at 2 because of a single very '
        'slow request; the count of side requests over 60 s is close in both runs.</p>'
        + _table(head, rows, "cmp"))
    return _section("max-concurrent", "Does <code>--max-concurrent</code> matter?", body)


def _long_context(data: dict) -> str:
    refs = data["refs"]
    groups, rows = [], []
    for code, label, cache, kv, sessions in LONG_CTX:
        c = _find(data, code, 262144)
        mark = ("†" if _get(c, "refused") else "") + ("‡" if _get(c, "needles_ok") is False else "")
        groups.append({"label": label + (" " + mark if mark else ""),
                       "values": {"worst slowdown": _get(c, "worst_ratio")}})
        rows.append([_e(sessions), cache, kv, _num(_get(c, "wired_peak"), unit=" GB"),
                     (str(c["refused"]) if _has_data(c) else "n/a"), _recall_per_session(c), _x(_get(c, "worst_ratio")),
                     RESULT_TEXT[_verdict(c)]])
    m4 = _get(_find(data, "w1c2m4", 262144), "worst_ratio")
    m4_measured = None if m4 is None else m4 * refs[262144] / refs["262144_measured"]
    table = _table(["Sessions", "Prompt cache in RAM", "KV cache", "Peak memory", "Refused / HTTP errors (client)", "Recall per session",
                    "Worst slowdown", "Result"], rows)
    body = (
        '<p class="s-note">Two 256K sessions fit only when the prompt cache kept in RAM is cut from 16 GB to '
        f'4 GB. That configuration passes with a warning: worst slowdown {_x(m4)} against the '
        f'{_sec(refs[262144])} reference, or {_x(m4_measured)} against the {_sec(refs["262144_measured"])} we '
        'measured for one 256K session alone over 3 runs. With the 4 GB cache, warm turns lose about a second '
        'restoring the cache from the SSD.</p>'
        '<p class="s-note"><b>Recall rule at 256K:</b> a session must get at least 11 of every '
        '13 answered checks (85%) right, so it may miss up to 2 of 13, the same as one 256K session alone. '
        'With the 8-bit KV cache it must miss none. The table shows each session’s count.</p>'
        + _legend([("var(--s1)", "worst slowdown")])
        + _panel(svg_grouped_bars(groups, ["worst slowdown"], 2.5, bands=BANDS),
                 _e(BAND_NOTE) + " † the server refused a request; ‡ a session missed more recall checks "
                 "than the rule allows. In the 256K + 32K configuration the slowest session is the 32K one.")
        + table
        + '<p class="s-note">Refused / HTTP errors (client): requests the client saw fail. The server log can '
        'count more refusals than the client sees, so the two numbers can differ.</p>')
    return _section("long-context", "256K: two long sessions", body)


def _claude_code_section(data: dict) -> str:
    cc = data["claude_code"]
    tasks = cc.get("tasks", {})
    names = {"a": "Task A: add a CLI flag", "b": "Task B: fix two bash bugs"}
    pairs = [{"label": names[t], "a": tasks.get(t, {}).get("alone_mean"),
              "b": tasks.get(t, {}).get("together_mean"), "a_label": "alone", "b_label": "together"}
             for t in ("a", "b")]
    per = [r / tasks[t]["alone_mean"] for t in tasks if tasks[t].get("alone_mean")
           for r in tasks[t].get("together_reps", [])]
    serial, pair = cc.get("serial_sum"), cc.get("pair_wall")
    later = None if serial is None or pair is None else (pair / serial - 1) * 100
    body = (
        f'<p class="s-note">Two real Claude Code {TEXT_FACTS["claude_code_version"]} sessions '
        '(<code>claude -p</code>) shared the everyday server setup (128K context, default '
        '<code>--max-concurrent 1</code>), each on a fixed coding task with the same model as both main and '
        'fast model. Every task was done, with no errors and no refusals. Each session took '
        f'{_span(per, _x)} its time alone, above the {RATIO_PASS:.1f}× rule.</p>'
        + _legend([("var(--s1)", "alone (mean)"), ("var(--s2)", "together (mean)")])
        + _panel(svg_paired_bars(pairs), "Wall time per task, seconds. The “alone” control has 2 repetitions per task "
                 "and “together” has 3.")
        + f'<p class="s-note"><b>Functional pass, time fail.</b> The pair finished in {_sec(pair)} on average; '
        f'the two tasks one after the other take {_sec(serial)}. Running them together finishes '
        f'{_num(later, "{:.0f}", "%")} later.</p>')
    return _section("claude-code", "Two real Claude Code sessions", body)


def _pds(data: dict) -> str:
    spec = [("w1c2a", "off (default), <code>--max-concurrent 2</code>"),
            ("w1c1x2", "off (default), <code>--max-concurrent 1</code>"),
            ("w1c2ap3", "<code>--prefill-decode-share 0.3</code>"),
            ("w1c2ap5", "<code>--prefill-decode-share 0.5</code>")]
    rows = []
    for code, label in spec:
        c = _find(data, code, 131072)
        rows.append([label, _x(_get(c, "worst_ratio")),
                     str(c["aux_over_60"]) if _has_data(c) else "n/a", _sec(_get(c, "aux_p95")),
                     _num(_get(c, "cold_ttft_s"), "{:.0f}", " s")])
    body = (
        '<p class="s-note"><code>--prefill-decode-share</code> makes generation keep a share of the time while '
        'another request reads its prompt. We tried it at 128K to clear the side-request wait. It did not: as '
        'many side requests waited over 60 s as without it, and the cold first token took about twice as '
        'long. <b>Not adopted.</b></p>'
        + _table(["Setting (two sessions + side requests, 128K)", "Worst slowdown", "Side requests over 60 s",
                  "Side-request p95", "Cold first token (median)"], rows))
    return _section("pds", "<code>--prefill-decode-share</code> 0.3 and 0.5", body)


def _learned(data: dict) -> str:
    def r(code, ctx):
        return _x(_get(_find(data, code, ctx), "worst_ratio"))
    cc = data["claude_code"]
    long_p95 = [_get(_find(data, code, ctx), "aux_p95") for code, ctx, _ in SIDE_ROWS if ctx != 32768]
    items = [
        f"{_e(data['server'])} already batches generation for this model at the default "
        "<code>--max-concurrent 1</code>; the flag is not a queue.",
        f"Two sessions is the most that passes: {r('w1c2a', 32768)} at 32K and {r('w1c2a', 131072)} at 128K. "
        f"Three fail ({r('w1c3a', 32768)} / {r('w1c3a', 131072)}), four fail ({r('w1c4a', 32768)} / "
        f"{r('w1c4a', 131072)} with side requests, {r('w1c4', 32768)} / {r('w1c4', 131072)} without).",
        "Total generation speed grows little with more sessions, so two sessions together are not faster: "
        f"two real Claude Code tasks took {_sec(cc.get('pair_wall'))} together against "
        f"{_sec(cc.get('serial_sum'))} one after the other.",
        "A short request that arrives while another session reads a long prompt waits for it "
        f"(p95 {_span(long_p95, _sec)} at 128K and 256K); neither <code>--max-concurrent</code> nor "
        "<code>--prefill-decode-share</code> removes the wait.",
        "Two 256K sessions fit only with a 4 GB prompt cache in RAM; with 16 GB or an 8-bit KV cache the "
        "server refused requests or the model missed a recall check.",
        "The everyday server setup stays as it was. The launcher gained a <code>256k</code> profile for two "
        "long sessions.",
    ]
    return _section("learned", "What we learned", "<ol class=\"learned\">" + "".join(
        f"<li>{i}</li>" for i in items) + "</ol>")


def _upstream() -> str:
    rows = [[f'<a href="{url}">{_e(name)}</a>', _e(kind), _e(state),
             what.format(gain=TEXT_FACTS["drowzeys_short_prompt_gain"])]
            for url, name, kind, state, what in UPSTREAM_ROWS]
    body = (_table(["Link", "Type", "State", "How it relates"], rows, "wide")
            + '<p class="s-note"><i>We have not opened an issue about the admission refusals below, and their '
            'cause is not confirmed.</i></p>')
    return _section("upstream", "Related upstream work", body)


def _refusals(data: dict) -> str:
    names = [_e(c["public_name"]) + ("" if _ctx_label(c).split()[0] in c["public_name"] else f", {_ctx_label(c)}")
             for c in data["configs"] if c.get("refused")]
    body = (
        '<p class="s-note">Some requests were refused before the server started reading them'
        + (": " + "; ".join(names) + "." if names else ".")
        + ' One of the server’s messages, verbatim:</p>'
        f'<blockquote><code>{_e(REFUSAL_QUOTE)}</code></blockquote>'
        '<p class="s-note">Read literally, the message lists more memory available plus memory the prompt cache '
        'can give back than the request needs, even after leaving out the part pinned by the request’s own '
        'prefix. It looks like an admission accounting problem in this server version, similar to '
        f'<a href="{UPSTREAM}/issues/528">issue #528</a>, whose fix is already in this version. '
        '<b>Cause not confirmed.</b></p>')
    return _section("refusals", "Admission refusals", body, "block card")


def _not_measured() -> str:
    items = ["The iQ-MLX 4.7 bpw build of the same model with two sessions.",
             "512K with two sessions (the 512K launcher profile forces one request at a time).",
             "mlx-serve 26.10.2, which changes batching at long context and the SSD cache, and PR #884 in a "
             "future release.",
             "More than four sessions. Three sessions ran only with side requests.",
             "A real queue in the client (a lock that sends one request at a time) on mlx-serve: this server "
             "version has no switch to turn batching off. The Splash update above measures it on Splash.",
             "An interactive Claude Code pair with real permission prompts and titles."]
    return _section("not-measured", "Not measured",
                    "<ul>" + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>")


def _reproduce(data: dict) -> str:
    rows, attrs = [], []
    for c in data["configs"]:
        has = _has_data(c)
        rows.append([_e(c["code"]), _e(c["public_name"]), str(c["n"]), _ctx_label(c),
                     ("yes" if c["aux"] else "no") if has else "n/a", _x(c["worst_ratio"]),
                     str(c["refused"]) if has else "n/a", _recall(c), _num(c["wired_peak"], unit=" GB"),
                     RESULT_TEXT[_verdict(c)]])
        attrs.append(f' data-config="{_e(c["code"])}-{_e(c["ctx"])}"')
    cmd = ("tools/scripts/serve-flashnext-daily-driver.sh        # everyday setup: 128K, 16 GB prompt cache\n"
           "tools/scripts/serve-flashnext-daily-driver.sh 256k   # two long sessions: 256K, 4 GB prompt cache\n\n"
           "# the 256k profile runs:\n"
           "mlx-serve --model \"$MODEL\" --serve --host 0.0.0.0 --port 11234 --metrics --mtp \\\n"
           "  --ssm-checkpoint-max 16 --prefix-cache-mem 4GB --prefix-cache-disk 100GB \\\n"
           "  --prefix-cache-entries 64 --ctx-size 262144 --max-concurrent 2")
    body = (
        '<p class="s-note">Server commands, from the repository root (<code>$MODEL</code> is the model '
        'directory):</p>'
        f'<pre><code>{_e(cmd)}</code></pre>'
        f'<p class="s-note">Runbook: <a href="{RUNBOOK_URL}">plan.md</a>. Raw results and stage reports: '
        f'<a href="{RESULTS_URL}">results/</a>. The data behind this page is embedded in it as JSON '
        '(<code>#data</code>).</p>'
        '<details><summary>All test configurations</summary>'
        '<p class="s-note">Result applies the pass rule to the worst slowdown (session, ÷ the session alone), '
        'then fails any configuration with a refused request or a recall miss. Recall counts only answered '
        'requests. Refused / HTTP errors (client) counts what the client saw; the server log can count more refusals. '
        '256K slowdowns use the 11.1 s reference.</p>'
        + _table(["Code", "Configuration", "Sessions", "Context", "Side requests", "Worst slowdown", "Refused / HTTP errors (client)",
                  "Recall", "Peak memory", "Result"], rows, "all", attrs)
        + "</details>")
    return _section("reproduce", "Reproduce and data", body)


def _footer(generated: str) -> str:
    rows = [[a, _e(b)] for a, b in TERMS]
    return ('<footer id="terms"><h2 class="sec">Terms in the repository</h2>'
            '<p class="s-note">The repository’s runbook and stage reports use internal names. This page uses '
            'the public names on the right.</p>'
            + _table(["Internal", "On this page"], rows, "wide")
            + f'<p class="s-note">Generated on {_e(generated)}. Runbook: <a href="{RUNBOOK_URL}">plan.md</a>. '
            f'Results: <a href="{RESULTS_URL}">results/</a>.</p></footer>')


CSS = """
:root{
  color-scheme: light;
  --plane:#f9f9f7; --surface:#fcfcfb; --surface-2:#f3f2ee;
  --ink:#0b0b0b; --ink-2:#52514e; --muted:#898781;
  --grid:#e1e0d9; --baseline:#c3c2b7; --border:rgba(11,11,11,0.10);
  --accent:#2a78d6; --warn:#b06a00; --warn-bg:#fbf1dd;
  --s1:#2a78d6; --s2:#eb6834; --s3:#1baf7a; --s4:#eda100;
  --s1l:#9ec5f4; --s2l:#f5b79a; --good:#0ca30c; --warn-s:#fab219; --crit:#d03b3b;
  --mono:"JetBrains Mono", ui-monospace, "SF Mono", Menlo, monospace;
  --sans: system-ui, -apple-system, "Segoe UI", sans-serif;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    color-scheme: dark;
    --plane:#0d0d0d; --surface:#1a1a19; --surface-2:#232321;
    --ink:#ffffff; --ink-2:#c3c2b7; --muted:#898781;
    --grid:#2c2c2a; --baseline:#383835; --border:rgba(255,255,255,0.10);
    --accent:#3987e5; --warn:#e0a63a; --warn-bg:#2a2312;
    --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500;
    --s1l:#86b6ef; --s2l:#f0a07c; --good:#0ca30c; --warn-s:#fab219; --crit:#d03b3b;
  }
}
:root[data-theme="dark"]{
  color-scheme: dark;
  --plane:#0d0d0d; --surface:#1a1a19; --surface-2:#232321;
  --ink:#ffffff; --ink-2:#c3c2b7; --muted:#898781;
  --grid:#2c2c2a; --baseline:#383835; --border:rgba(255,255,255,0.10);
  --accent:#3987e5; --warn:#e0a63a; --warn-bg:#2a2312;
  --s1:#3987e5; --s2:#d95926; --s3:#199e70; --s4:#c98500;
  --s1l:#86b6ef; --s2l:#f0a07c; --good:#0ca30c; --warn-s:#fab219; --crit:#d03b3b;
}
*{box-sizing:border-box}
html,body{margin:0}
body{background:var(--plane); color:var(--ink); font-family:var(--sans); line-height:1.5; -webkit-font-smoothing:antialiased}
.wrap{max-width:1080px; margin:0 auto; padding:32px 16px 64px}
header{display:flex; flex-wrap:wrap; gap:16px 32px; align-items:flex-end; justify-content:space-between}
h1{font-size:1.7rem; font-weight:700; letter-spacing:-0.02em; margin:0; text-wrap:balance}
.eyebrow{font-family:var(--mono); font-size:0.72rem; letter-spacing:0.14em; text-transform:uppercase; color:var(--muted); margin:0 0 6px}
button.theme{font-family:var(--mono); font-size:0.74rem; color:var(--ink-2); background:var(--surface); border:1px solid var(--border); border-radius:7px; padding:7px 12px; cursor:pointer}
button.theme:focus-visible{outline:2px solid var(--accent); outline-offset:2px}
a{color:var(--accent)}
code{font-family:var(--mono); font-size:0.88em; background:var(--surface-2); padding:1px 5px; border-radius:4px; overflow-wrap:anywhere}
h2.sec{font-size:1.1rem; margin:0 0 6px; letter-spacing:-0.01em}
.s-note{color:var(--ink-2); font-size:0.92rem; margin:0 0 12px; max-width:82ch}
.s-note b{color:var(--ink)}
section.block{margin-top:34px}
.card{background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:16px}
.hero-lead{font-size:1.06rem; line-height:1.55; max-width:72ch; margin:18px 0 0; color:var(--ink)}
.tiles{display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr)); gap:12px; margin-top:20px}
.tile{background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:14px 16px}
.tile .t-lab{font-family:var(--mono); font-size:0.68rem; letter-spacing:0.1em; text-transform:uppercase; color:var(--muted); margin:0}
.tile .t-big{font-size:1.8rem; line-height:1.1; font-weight:700; margin:6px 0 4px; color:var(--ink); font-variant-numeric:tabular-nums}
.tile .t-sub{font-size:0.84rem; color:var(--ink-2); margin:0; line-height:1.4}
.tile .t-other{font-size:0.78rem; color:var(--muted); margin:8px 0 0; border-top:1px solid var(--border); padding-top:6px}
.bands{display:flex; flex-wrap:wrap; gap:6px 10px; align-items:center; font-size:0.84rem; color:var(--ink-2); margin:18px 0 8px}
.band-chip{padding:2px 9px; border-radius:5px; color:var(--ink); font-weight:600}
.band-chip.good{background:color-mix(in srgb, var(--good) 18%, transparent)}
.band-chip.ok{background:color-mix(in srgb, var(--warn-s) 24%, transparent)}
.band-chip.poor{background:color-mix(in srgb, var(--crit) 18%, transparent)}
.band-rule{font-size:0.8rem; color:var(--muted)}
.s-note.q{font-style:italic}
.chip .sw.hatch{background:repeating-linear-gradient(45deg, var(--muted) 0 2px, transparent 2px 5px); border:1px solid var(--muted)}
.chip .sw.ring{background:var(--surface); border:2px solid var(--s2); border-radius:50%}
.chart text.ttl{font-weight:600; fill:var(--ink)}
.chart text.lbl,.chart text.tick{fill:var(--ink-2)}
.chart text.value{fill:var(--ink)}
details.tbl{margin:6px 0 0; font-size:0.84rem}
details.tbl summary{font-weight:500; color:var(--ink-2); font-size:0.8rem; margin:0}
details.tbl table{margin-top:6px}
details.appx>summary{font-size:0.95rem}
table.cov td{font-family:var(--sans); text-align:center; font-size:1rem}
table.cov td:first-child{text-align:left; font-size:0.84rem}
.cov.measured{color:var(--ink)} .cov.running{color:var(--warn)} .cov.missing{color:var(--muted)}
.two-col{display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr)); gap:16px; align-items:start}
.illus:empty{display:none}
.gloss{display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr)); gap:10px 18px; margin:0}
.gloss dt{font-family:var(--mono); font-size:0.72rem; letter-spacing:0.08em; text-transform:uppercase; color:var(--accent)}
.gloss dd{margin:2px 0 0; font-size:0.88rem; color:var(--ink-2)}
.legend{display:flex; flex-wrap:wrap; gap:6px 18px; margin:10px 0 6px}
.chip{display:inline-flex; align-items:center; gap:7px; font-size:0.84rem; color:var(--ink-2)}
.chip .sw{width:12px; height:12px; border-radius:3px; flex:none}
.panel{background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:14px 14px 10px; margin:6px 0 12px}
.chart{color:var(--ink-2); padding-left:30px}
.chart svg{width:100%; max-width:760px; height:auto; display:block; margin:0 auto; overflow:visible; font-family:var(--sans); font-variant-numeric:tabular-nums}
.chart rect.s1,.chart rect.a,.chart circle.p50{fill:var(--s1)}
.chart rect.s2,.chart rect.b,.chart circle.p95{fill:var(--s2)}
.chart line.span{stroke:var(--s2)}
.chart text.na{fill:var(--muted)}
.p-interp{font-size:0.82rem; color:var(--ink-2); margin:8px 2px 0; line-height:1.4; border-top:1px solid var(--border); padding-top:8px}
.tbl-scroll{overflow-x:auto; border:1px solid var(--border); border-radius:10px; background:var(--surface); margin:0 0 12px}
table{border-collapse:collapse; width:100%; font-size:0.84rem}
th,td{padding:7px 10px; text-align:right; font-variant-numeric:tabular-nums; font-family:var(--mono); vertical-align:top}
th{font-size:0.72rem; letter-spacing:0.04em; color:var(--muted); font-weight:500; border-bottom:1px solid var(--border); background:var(--surface)}
td:first-child,th:first-child{text-align:left}
tbody tr:hover{background:var(--surface-2)}
table.wide td,table.wide th{text-align:left; font-family:var(--sans)}
table.wide td:last-child{min-width:260px}
table.all{min-width:860px}
table.all td:nth-child(2){text-align:left; font-family:var(--sans)}
ol.learned{margin:0; padding-left:22px; display:grid; gap:8px; max-width:82ch}
ol.learned li{font-size:0.92rem; color:var(--ink-2)}
blockquote{margin:0 0 12px; padding:10px 14px; border-left:3px solid var(--warn); background:var(--warn-bg); border-radius:6px}
blockquote code{background:none; padding:0; font-size:0.82rem}
pre{background:var(--surface-2); border:1px solid var(--border); border-radius:10px; padding:12px 14px; overflow-x:auto; font-size:0.8rem}
pre code{background:none; padding:0; overflow-wrap:normal}
details{margin-top:8px}
summary{cursor:pointer; font-weight:600; margin:0 0 10px}
.card h3{font-size:1rem; margin:22px 0 8px}
ul.tips{margin:14px 0; padding-left:22px; display:grid; gap:8px; max-width:82ch}
ul.tips li{font-size:0.92rem; color:var(--ink-2)}
ul.tips b{color:var(--ink)}
.callout{margin:0 0 12px; padding:10px 14px; border-left:3px solid var(--warn); background:var(--warn-bg); border-radius:6px; font-size:0.92rem}
footer{margin-top:48px; padding-top:20px; border-top:1px solid var(--border)}
"""

THEME_JS = """
const root=document.documentElement, btn=document.getElementById("themeBtn");
function label(){ btn.textContent="theme: "+(root.getAttribute("data-theme")||"auto"); }
btn.addEventListener("click",()=>{
  const cur=root.getAttribute("data-theme"), next=cur==null?"light":cur==="light"?"dark":null;
  if(next) root.setAttribute("data-theme",next); else root.removeAttribute("data-theme");
  try{ next?localStorage.setItem("theme",next):localStorage.removeItem("theme"); }catch(e){}
  label();
});
try{ const saved=localStorage.getItem("theme"); if(saved) root.setAttribute("data-theme",saved); }catch(e){}
label();
"""


def _payload(data: dict) -> dict:
    return dict(data, text_facts=TEXT_FACTS)


def render(data: dict, generated: Optional[str] = None) -> str:
    generated = generated or datetime.date.today().isoformat()
    payload = json.dumps(_payload(data), ensure_ascii=False).replace("</", "<\\/")
    import report_sections as S  # imported here: report_sections imports this module
    labels = " · ".join(s["label"] for s in data["servers"])
    eyebrow = " · ".join(["Qwen3.8 Flash-Next", labels, data["rig"], "2026-10-17 to 2026-10-30"])
    v = data["scenarios"]["verdict"]
    desc = (f"One Claude Code session on a local Flash-Next server: {v['one']['word'] or 'n/m'}. Two at once: "
            f"{v['two']['word'] or 'n/m'}. Three or more: {v['many']['word'] or 'n/m'}. Measured in seconds a "
            "person waits, on Splash 1.5.0 and mlx-serve.")
    if data.get("splash178"):
        eyebrow = " · ".join(["Qwen3.8 Flash-Next", "Splash 1.7.8", data["rig"],
                              "updated " + SPLASH178_DATES[-1], "first tests 2026-10-17 to 2026-10-30"])
        w = S.verdict_178(data["splash178"])
        desc = (f"One Claude Code session on a local Flash-Next server: {w['one']}. Two at once: {w['two']}. "
                f"Three or more: {w['many']}. Measured in seconds a person waits, on Splash 1.7.8, with Splash 1.7.7, "
                "Splash 1.5.0 and mlx-serve as same-day controls.")
    parts = [
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n',
        f"<title>{_e(TITLE)}</title>\n",
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n',
        f'<meta name="description" content="{_e(desc)}">\n',
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700'
        '&display=swap">\n',
        f"<style>{CSS}</style>\n</head>\n<body>\n<div class=\"wrap\">\n",
        f'<header><div><p class="eyebrow">{_e(eyebrow)}</p><h1>{_e(H1)}</h1></div>'
        '<button class="theme" id="themeBtn" type="button">theme: auto</button></header>\n', HATCH_DEFS,
        S.hero(data), S.update_178(data), S.one_session(data), S.two_sessions(data), S.worst_case(data), S.many_sessions(data),
        S.long_context(data), S.recommendation(data), S.coverage(data), S.appendix(data), "\n", _footer(generated),
        "\n</div>\n",
        f'<script id="data" type="application/json">{payload}</script>\n',
        f"<script>{THEME_JS}</script>\n</body>\n</html>\n",
    ]
    return "".join(parts)


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Render the public Flash-Next concurrency report page.")
    p.add_argument("--results-dir", default=str(RESULTS))
    p.add_argument("--out-html", default=str(REPO / "reports" / "qwen38-flashnext-concurrency.html"))
    p.add_argument("--out-json", default=str(RESULTS / "report-data.json"))
    p.add_argument("--splash-results-dir", default=str(SPLASH_RESULTS))
    p.add_argument("--campaign-b-dir", default=str(CAMPAIGN_B_RESULTS),
                   help="results of the Claude Code campaign (claude-summary-splash.json, claude-summary-mlx.json)")
    p.add_argument("--tbench-status", nargs="*", default=[str(x) for x in TBENCH_STATUS])
    p.add_argument("--splash178-summary", default=str(SPLASH178_SUMMARY),
                   help="section9.json of the December Splash 1.7.8 campaign; an empty value renders the October page")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parser().parse_args(argv)
    campaign_b, splash_dir = Path(args.campaign_b_dir), Path(args.splash_results_dir)
    claude_dirs = {"splash": campaign_b if (campaign_b / "claude-summary-splash.json").exists() else splash_dir,
                   "mlx": campaign_b, "legacy": Path(args.results_dir)}
    data = collect(Path(args.results_dir), splash_dir, claude_dirs, [Path(x) for x in args.tbench_status],
                   Path(args.splash178_summary) if args.splash178_summary else None)
    out_html, out_json = Path(args.out_html), Path(args.out_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render(data), encoding="utf-8")
    out_json.write_text(json.dumps(_payload(data), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
