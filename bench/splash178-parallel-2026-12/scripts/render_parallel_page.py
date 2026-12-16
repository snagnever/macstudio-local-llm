#!/usr/bin/env python3
"""Render the public page about running parallel Claude Code sessions on Splash 1.7.8.

Every number comes from results/section9.json. The page reuses the CSS, the theme script and the chart helpers of
the concurrency page (bench/flashnext-concurrency-2026-10/scripts), so the two pages look the same.

    python3 bench/splash178-parallel-2026-12/scripts/render_parallel_page.py \\
        [--summary results/section9.json] [--out-html reports/qwen38-flashnext-parallel-sessions.html]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional, Sequence

HERE = Path(__file__).resolve().parent
CAMPAIGN = HERE.parent
REPO = CAMPAIGN.parents[1]
sys.path.insert(0, str(REPO / "bench" / "flashnext-concurrency-2026-10" / "scripts"))
import render_report as RR  # noqa: E402
import report_sections as RS  # noqa: E402
from report_charts import svg_band_bars, svg_dumbbell, svg_lines, table_view  # noqa: E402

SUMMARY = CAMPAIGN / "results" / "section9.json"
OUT_HTML = REPO / "reports" / "qwen38-flashnext-parallel-sessions.html"
TITLE = "How many Claude Code sessions can one Mac Studio run at once?"
RIG = "Mac Studio M4 Max 128 GB"
DATES = ("2026-12-08", "2026-12-09")
GITHUB = "https://github.com/snagnever/macstudio-local-llm"
PLAN_URL = f"{GITHUB}/blob/main/bench/splash178-parallel-2026-12/plan.md"
SUMMARY_URL = f"{GITHUB}/blob/main/bench/splash178-parallel-2026-12/results/summary.md"
JSON_URL = f"{GITHUB}/blob/main/bench/splash178-parallel-2026-12/results/section9.json"
RULE = 2.0  # the campaign rule: the worst session at most 2.0x one session alone
# Source: results/summary.md. Claude Code 2.1.292 in October; Splash 1.5.0 ran the two tasks in sequence in 416.0 s.
OCTOBER = {"claude_code": "2.1.292", "v150_serial_s": 416.0}
CLAUDE_CODE = "2.1.337"

# One color per server on every chart (CSS variables of the concurrency page).
CELLS = [("v178", "Splash 1.7.8", "s1"), ("v177", "Splash 1.7.7", "s3"), ("v150", "Splash 1.5.0", "s4"),
         ("mlx", "mlx-serve 26.10.3", "s2")]
LABEL = {k: lab for k, lab, _ in CELLS} | {"v178c8": "Splash 1.7.8, limit 8"}
SERIES = {k: s for k, _, s in CELLS} | {"v178c8": "s1l"}
PROFILES = [("alone", "1 session"), ("pair", "2 sessions"), ("subagents", "2 sessions + subagents")]

_e = RR._e


def _n(v: Optional[float], fmt: str = "{:.1f}", unit: str = "") -> str:
    return "n/m" if v is None else fmt.format(v) + (f" {unit}" if unit else "")


def _p(v: Optional[float]) -> str:
    return "n/m" if v is None else f"{abs(v) * 100:.0f}% {'sooner' if v >= 0 else 'later'}"


def collect(path: Path = SUMMARY) -> dict[str, Any]:
    u = json.loads(Path(path).read_text(encoding="utf-8"))
    st = u["streams"]["v178"]
    ratios = [st[ctx][n]["ratio"] for ctx in ("32768", "131072") for n in ("3", "4")]
    c = u["claude"]["v178"]
    return {"s9": u, "slow_lo": min(ratios), "slow_hi": max(ratios),
            "sub_over_serial": c["sub_wall_s"] / c["serial_sum_s"]}


def _tile(lab: str, big: str, sub: str, other: str = "") -> str:
    o = f'<p class="t-other">{other}</p>' if other else ""
    return (f'<div class="tile"><p class="t-lab">{_e(lab)}</p><p class="t-big">{big}</p>'
            f'<p class="t-sub">{sub}</p>{o}</div>')


def _legend(cells: Sequence[str]) -> str:
    chips = "".join(f'<span class="chip"><span class="sw" style="background:var(--{SERIES[k]})"></span>'
                    f"{_e(LABEL[k])}</span>" for k in cells)
    return f'<div class="legend">{chips}<span class="chip"><span class="sw hatch"></span>not measured (n/m)</span></div>'


def _panel(chart: str, table: str, caption: str = "") -> str:
    cap = f'<p class="p-interp">{caption}</p>' if caption else ""
    return f'<div class="panel"><div class="chart">{chart}</div>{table}{cap}</div>'


def _sec(sid: str, title: str, question: str, body: str) -> str:
    return (f'<section id="{sid}" class="block"><h2 class="sec">{_e(title)}</h2>'
            f'<p class="s-note q">{_e(question)}</p>{body}</section>')


def hero(d: dict[str, Any]) -> str:
    cl = d["s9"]["claude"]
    c, old, m = cl["v178"], cl["v150"], cl["mlx"]
    st = d["s9"]["streams"]
    tiles = [
        _tile("Two sessions", "Yes",
              f"The pair finishes the two tasks {_p(c['time_saved'])} than one after the other.",
              f"Same day: Splash 1.5.0 {_p(old['time_saved'])}, mlx-serve 26.10.3 {_p(m['time_saved'])}"),
        _tile("Reply starts, two sessions", _n(c["pair"]["ttft_p50"], unit="s"),
              f"Median. One session alone: {_n(c['alone']['ttft_p50'], unit='s')}. The second session does not "
              "delay the reply.",
              f"90th percentile: {_n(c['pair']['ttft_p90'], unit='s')} (Splash 1.5.0: "
              f"{_n(old['pair']['ttft_p90'], unit='s')})"),
        _tile("Three or more sessions", "No",
              f"Each turn runs {d['slow_lo']:.1f}× to {d['slow_hi']:.1f}× slower than one session alone. The rule "
              f"allows {RULE:.1f}×.",
              f"Subagents: the pair takes {d['sub_over_serial']:.1f}× the time of the two tasks in sequence"),
        _tile("Side call, four sessions", _n(st["v178"]["131072"]["4"]["aux_p95"], "{:.0f}", "s"),
              "95th percentile of a 1-second permission check at 128K, with the default limit of 4 requests.",
              f"With <code>--max-concurrent-requests 8</code>: {_n(st['v178c8']['131072']['4']['aux_p95'], unit='s')}"),
    ]
    lead = (f"Two Claude Code sessions on one local Qwen3.8 Flash-Next server ({_e(RIG)}) finish sooner together "
            f"than one after the other, on Splash 1.7.8. Three or more do not. Measured on {DATES[0]} and "
            f"{DATES[1]} with real Claude Code {CLAUDE_CODE} sessions and synthetic sessions. Splash 1.7.7, Splash "
            "1.5.0 and mlx-serve 26.10.3 ran on the same days as controls.")
    return (f'<section id="verdict" class="hero"><p class="hero-lead">{lead}</p>'
            f'<div class="tiles">{"".join(tiles)}</div>{RS._band_chips()}</section>')


def time_section(d: dict[str, Any]) -> str:
    cl = d["s9"]["claude"]
    rows = [{"label": lab, "series": SERIES[k], "alone": cl[k]["serial_sum_s"], "pair": cl[k]["pair_wall_s"]}
            for k, lab, _ in CELLS]
    vmax = 450
    chart = svg_dumbbell("Two tasks: one after the other → as a pair", rows, vmax, "s", None, "s1")
    chart = chart.replace(", alone: ", ", one after the other: ").replace(", pair: ", ", as a pair: ")
    tbl = table_view(["server", "one after the other, s", "as a pair, s", "pair against sequence"],
                     [[lab, _n(cl[k]["serial_sum_s"]), _n(cl[k]["pair_wall_s"]), _p(cl[k]["time_saved"])]
                      for k, lab, _ in CELLS])
    sub = [{"label": LABEL[k], "series": SERIES[k], "value": cl[k]["sub_wall_s"]}
           for k in ("v178", "v178c8", "v177", "v150", "mlx")]
    chart2 = svg_band_bars("The same two tasks as a pair with subagents", sub, 900, "s", None)
    tbl2 = table_view(["server", "pair with subagents, s"], [[r["label"], _n(r["value"])] for r in sub])
    c = cl["v178"]
    body = (_legend(["v178", "v177", "v150", "mlx"])
            + _panel(chart, tbl,
                     f"Light circle: the sum of two sessions alone. Full circle: the same two tasks as a pair. "
                     f"<b>On Splash 1.7.8 the pair finishes {_p(c['time_saved'])}.</b> On Splash 1.5.0 it finishes "
                     f"{_p(cl['v150']['time_saved'])}. The campaign ran no single sessions on Splash 1.7.7 (n/m).")
            + _panel(chart2, tbl2,
                     f"Subagents do not pay: on Splash 1.7.8 the pair with subagents takes "
                     f"{_n(c['sub_wall_s'], '{:.0f}', 's')}, {d['sub_over_serial']:.1f}× the "
                     f"{_n(c['serial_sum_s'], '{:.0f}', 's')} of the two tasks in sequence. The limit of 8 requests "
                     f"gives {_n(cl['v178c8']['sub_wall_s'], '{:.0f}', 's')}. Splash 1.7.7: one of 4 runs left a "
                     "task undone, so its time is the mean of the other 3 runs."))
    return _sec("time", "1. Two tasks, together or one after the other",
                "Do two sessions finish the work sooner than one session doing it twice?", body)


def reply_section(d: dict[str, Any]) -> str:
    cl = d["s9"]["claude"]
    panels = []
    for prof, name in PROFILES[1:]:
        rows = [{"label": lab, "series": SERIES[k], "value": (cl[k].get(prof) or {}).get("ttft_p90")}
                for k, lab, _ in CELLS]
        panels.append(_panel(svg_band_bars(f"Reply starts, 90th percentile: {name}", rows, 15, "s", "ttft"),
                             table_view(["server", "median, s", "90th percentile, s"],
                                        [[lab, _n((cl[k].get(prof) or {}).get("ttft_p50")),
                                          _n((cl[k].get(prof) or {}).get("ttft_p90"))] for k, lab, _ in CELLS])))
    rows = [{"label": lab, "series": SERIES[k], "value": None,
             "lo": (cl[k].get("pair") or {}).get("tps_min"), "hi": (cl[k].get("pair") or {}).get("tps_p50")}
            for k, lab, _ in CELLS]
    panels.append(_panel(svg_band_bars("Generation with two sessions: slowest turn to median", rows, 140, "tok/s", "tps"),
                         table_view(["server", "slowest turn, tok/s", "median, tok/s"],
                                    [[r["label"], _n(r["lo"]), _n(r["hi"])] for r in rows]),
                         "Generation speed of each request. The bar runs from the slowest turn to the median."))
    note = ("Seconds until the first token of a turn, with the prompt already cached. The bands: up to 2 s is good, "
            "up to 5 s is acceptable.")
    return _sec("reply", "2. What one turn feels like with two sessions",
                "Does the second session make the first one wait?",
                f'<p class="s-note">{note}</p>' + _legend(["v178", "v177", "v150", "mlx"]) + "".join(panels))


def _fit_lines(svg: str, ymax: float, labels: Sequence[str]) -> str:
    """Adapt a svg_lines chart (plot: left 50, width 390, top 26, height 160) to this page.

    It adds the 2.0x rule line, names the x axis, and drops the end labels: the 32K and 128K lines of Splash 1.7.8
    end at the same value, so their labels overlap. The legend, the tooltips and the table name every line."""
    for lab in labels:
        svg = re.sub(rf'<text[^>]*>{re.escape(_e(lab))} [^<]*</text>', "", svg)
    svg = svg.replace("sessions (a subagent counts as one more)", "sessions at once")
    y = 26 + 160 - RULE / ymax * 160
    extra = (f'<line x1="50" y1="{y:.1f}" x2="440" y2="{y:.1f}" stroke="var(--crit)" stroke-dasharray="4 3"/>'
             f'<text x="440" y="{y + 15:.1f}" class="tick" text-anchor="end">rule: {RULE:.1f}×</text>')
    return svg.replace("</svg>", extra + "</svg>")


def many_section(d: dict[str, Any]) -> str:
    st = d["s9"]["streams"]

    def pts(cell: str, ctx: str) -> dict[int, dict[str, float]]:
        return {int(n): {"y": x["ratio"]} for n, x in st.get(cell, {}).get(ctx, {}).items() if x["ratio"] is not None}

    series = [{"key": "s1", "label": "Splash 1.7.8, 128K", "points": pts("v178", "131072")},
              {"key": "s1l", "label": "Splash 1.7.8, 32K", "points": pts("v178", "32768")},
              {"key": "s3", "label": "Splash 1.7.7, 128K", "points": pts("v177", "131072")},
              {"key": "s4", "label": "Splash 1.5.0, 128K", "points": pts("v150", "131072")}]
    ymax = 4.0
    chart = _fit_lines(svg_lines("Slowdown of the worst session", series, [1, 2, 3, 4], ymax, "×"), ymax,
                       [s["label"] for s in series])

    def cell(c: str, ctx: str, n: str) -> str:
        x = st.get(c, {}).get(ctx, {}).get(n)
        return "n/m" if not x else f"{x['worst_s']:.1f} s ({x['ratio']:.2f}×)" if x["ratio"] is not None else f"{x['worst_s']:.1f} s"

    tbl = table_view(["sessions", "Splash 1.7.8, 32K", "Splash 1.7.8, 128K", "Splash 1.7.7, 128K", "Splash 1.5.0, 128K"],
                     [[n, cell("v178", "32768", n), cell("v178", "131072", n), cell("v177", "131072", n),
                       cell("v150", "131072", n)] for n in "1234"])
    two = st["v178"]["131072"]["2"]
    legend = ('<div class="legend">' + "".join(
        f'<span class="chip"><span class="sw" style="background:var(--{s["key"]})"></span>{_e(s["label"])}</span>'
        for s in series) + "</div>")
    caption = (f"Worst turn time of any session, divided by one session alone on the same server and context. "
               f"<b>Three and four sessions fail the rule on every server.</b> Two synthetic sessions at 128K "
               f"reach {two['ratio']:.1f}× on Splash 1.7.8: these sessions read and write without pause, so the "
               "test is harsher than real Claude Code sessions, which pause for tools. Every session found the "
               "control phrases in its context.")
    return _sec("many", "3. Three or more sessions", "What happens past two sessions?",
                legend + _panel(chart, tbl, caption))


def side_section(d: dict[str, Any]) -> str:
    st = d["s9"]["streams"]
    rows = [{"label": LABEL[c], "series": SERIES[c], "value": st[c]["131072"]["4"]["aux_p95"]}
            for c in ("v178", "v178c8", "v150")]
    chart = svg_band_bars("Side call with four sessions at 128K, 95th percentile", rows, 160, "s", "side")

    def aux(c: str, ctx: str, n: str) -> str:
        x = st.get(c, {}).get(ctx, {}).get(n)
        return _n(x.get("aux_p95") if x else None, unit="s")

    tbl = table_view(["sessions", "Splash 1.7.8, 32K", "Splash 1.7.8, 128K", "Splash 1.7.8 limit 8, 128K",
                      "Splash 1.5.0, 128K"],
                     [[n, aux("v178", "32768", n), aux("v178", "131072", n), aux("v178c8", "131072", n),
                       aux("v150", "131072", n)] for n in "234"])
    caption = ("Claude Code sends short side calls beside the sessions, such as a 1-second permission check. "
               "Splash 1.7.8 runs at most 4 requests at once by default, and four sessions plus the side call are "
               "five, so the side call waits for a free slot. <code>--max-concurrent-requests 8</code> removes the "
               "wait. With two or three sessions the side call stays under 6 s.")
    return _sec("side", "4. Short side calls", "Does a short request get stuck behind long sessions?",
                _legend(["v178", "v178c8", "v150"]) + _panel(chart, tbl, caption))


def long_section(d: dict[str, Any]) -> str:
    l8, l7 = d["s9"]["long256"]["v178"], d["s9"]["long256"]["v177"]
    rows = [["Splash 1.7.8", _n(l8["worst_s"], unit="s"), " / ".join(f"{x:.1f}" for x in l8["reps"]),
             _n(l8["wired_gb"], unit="GB"), _n(l8["claim_wait_max_s"], unit="s")],
            ["Splash 1.7.7", _n(l7["worst_s"], unit="s"), " / ".join(f"{x:.1f}" for x in l7["reps"]),
             _n(l7["wired_gb"], unit="GB"), _n(l7["claim_wait_max_s"], unit="s")]]
    note = (f"Two synthetic sessions at 262144 context fit on Splash 1.7.8 without settings: worst turn "
            f"{_n(l8['worst_s'], unit='s')}, against {_n(l7['worst_s'], unit='s')} on Splash 1.7.7 the same day, "
            "with no wait for memory.")
    return _sec("long", "5. Two long sessions at 256K", "Do two long sessions still fit in memory?",
                f'<p class="s-note">{note}</p>'
                + RR._table(["server", "worst turn", "runs, s", "wired memory", "longest memory wait"], rows, "wide"))


def recommend_section(d: dict[str, Any]) -> str:
    cl = d["s9"]["claude"]
    c = cl["v178"]
    rows = [["Up to two Claude Code sessions", "Splash 1.7.8",
             f"the pair finishes {_p(c['time_saved'])} than one task after the other; the reply starts in "
             f"{_n(c['pair']['ttft_p50'], unit='s')}"],
            ["Three sessions, or parallel subagents", "do not",
             f"{d['slow_lo']:.1f}× or slower per turn; a pair with subagents takes {d['sub_over_serial']:.1f}× "
             "the time of the two tasks in sequence"],
            ["Concurrency limit", "keep the default (4)",
             "the limit of 8 frees the side call with four sessions but does not make the subagent pair faster"],
            ["Two long (256K) sessions", "Splash 1.7.8", "fits without settings and with no wait for memory"],
            ["Pairs on Splash 1.5.0", "do not",
             f"the pair finishes {_p(cl['v150']['time_saved'])}, and the reply starts at "
             f"{_n(cl['v150']['pair']['ttft_p90'], unit='s')} at the 90th percentile"]]
    return _sec("recommend", "6. What to do", "How should I run parallel sessions on this Mac Studio?",
                RR._table(["use", "choice", "why"], rows, "wide"))


def numbers_section(d: dict[str, Any]) -> str:
    cl = d["s9"]["claude"]
    head = ["server", "profile", "tok/s, median", "tok/s, slowest turn", "reply starts, median (s)",
            "reply starts, 90th pct (s)", "requests at once, max", "tasks done"]
    rows = []
    for k in ("v178", "v178c8", "v177", "v150", "mlx"):
        for prof, name in PROFILES:
            p = cl[k].get(prof)
            if not p:
                continue
            rows.append([_e(LABEL[k]), name, _n(p["tps_p50"]), _n(p["tps_min"]), _n(p["ttft_p50"]),
                         _n(p["ttft_p90"]), str(p["max_concurrent"]), f"{p['tasks_done']}/{p['tasks']}"])
    return _sec("numbers", "Every number from the real sessions", "", RR._table(head, rows, "wide"))


def method_items(serial_s: float) -> list[str]:
    items = [
        f"Machine: {RIG}. Model: Qwen3.8 Flash-Next. On Splash, the ukisai Swift 1.5 GGUF IQ4_XS with the DFlash2 "
        "draft model. On mlx-serve 26.10.3, the Dankpaws Swift 1.5 MLX 4.7 bpw, without <code>--max-concurrent</code>.",
        f"Real sessions: Claude Code {CLAUDE_CODE} in every run, two coding tasks at 131072 context, one fresh server "
        "per run. 2 runs alone and 3 runs as a pair per server. Zero HTTP errors. The server log and the proxy count "
        "the same requests, so no other client used the server.",
        "Synthetic sessions: 1 to 4 sessions that read and write without pause, at 32K and 128K, 3 runs per "
        "configuration, with side calls beside them.",
        "The queue ran 58 configurations from 2026-12-08 20:42 to 2026-12-09 14:21.",
        f"October numbers do not compare with these. Claude Code moved from {OCTOBER['claude_code']} to {CLAUDE_CODE}, "
        f"and Splash 1.5.0 ran the two tasks in sequence in {OCTOBER['v150_serial_s']:.0f} s in October and in "
        f"{serial_s:.0f} s in December.",
    ]
    return items


def render(d: dict[str, Any]) -> str:
    items = method_items(d["s9"]["claude"]["v150"]["serial_sum_s"])
    method = ('<section id="method" class="block"><h2 class="sec">How it was measured</h2><ul class="tips">'
              + "".join(f"<li>{x}</li>" for x in items) + "</ul>"
              f'<p class="s-note">Runbook: <a href="{PLAN_URL}">plan.md</a>. Data: <a href="{SUMMARY_URL}">campaign '
              f'summary</a> and <a href="{JSON_URL}">section9.json</a>. More context: '
              '<a href="qwen38-flashnext-concurrency.html">Can one Mac Studio serve Claude Code?</a> and the '
              '<a href="qwen38-flashnext-rig-card.html#concurrency">Flash Next card</a>.</p></section>')
    c = d["s9"]["claude"]["v178"]
    desc = (f"Two Claude Code sessions on Splash 1.7.8 finish {_p(c['time_saved'])} than one after the other. Three "
            f"or more run {d['slow_lo']:.1f}×–{d['slow_hi']:.1f}× slower per turn. Measured on a {RIG}.")
    eyebrow = " · ".join(["Qwen3.8 Flash-Next", "Splash 1.7.8", RIG, f"{DATES[0]} to {DATES[1]}"])
    # The shared CSS (ul.tips included) has light tints only for s1 and s2; the dumbbell needs s3l and s4l.
    css = RR.CSS + ":root{--s3l:#8fd9bd; --s4l:#f6d27a}\n"
    return "".join([
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n',
        f"<title>{_e(TITLE)}</title>\n",
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n',
        f'<meta name="description" content="{_e(desc)}">\n',
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700'
        '&display=swap">\n',
        f"<style>{css}</style>\n</head>\n<body>\n<div class=\"wrap\">\n",
        f'<header><div><p class="eyebrow">{_e(eyebrow)}</p><h1>{_e(TITLE)}</h1></div>'
        '<button class="theme" id="themeBtn" type="button">theme: auto</button></header>\n', RR.HATCH_DEFS,
        hero(d), time_section(d), reply_section(d), many_section(d), side_section(d), long_section(d),
        recommend_section(d), numbers_section(d), method,
        f'\n<footer><p class="s-note">Generated from section9.json of {DATES[1]}.</p></footer>\n</div>\n',
        f"<script>{RR.THEME_JS}</script>\n</body>\n</html>\n",
    ])


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--summary", default=str(SUMMARY))
    p.add_argument("--out-html", default=str(OUT_HTML))
    a = p.parse_args(argv)
    Path(a.out_html).write_text(render(collect(Path(a.summary))), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
