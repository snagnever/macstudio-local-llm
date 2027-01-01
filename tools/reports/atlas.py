# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Write reports/benchmark-atlas.html: the benchmarks of the market, their published scores, and what this repository runs.

usage: uv run tools/reports/atlas.py            write the page, with its "Full stack" section
       uv run tools/reports/atlas.py --check    exit 1 if the data has an error or the page is stale

Data, in tools/reports/atlas/:
  market.yaml   one entry per public benchmark: what it is, what it tests, how it is graded, its published scores
  cards.yaml    the scores that the makers print in the model cards of the models that ran here
  rig.yaml      the tests of this repository: the state of each one, its variation and its results
Each published score has the address of the page where somebody read it, and a date. Never write a score from memory.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import yaml

import drivers
import page as page_frame
import stack
from atlas_drawings import DRAWINGS, drawing

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = HERE / "atlas"
PAGE = "benchmark-atlas.html"
GITHUB = drivers.GITHUB
STATES = {  # id: (label, heading, explanation)
    "standard": ("In use", "In use", "Current campaigns run them. The first one is the standard for the quality of a new model or a new quantization, and the second one is the standard for its tool calls."),
    "regression": ("Regression test", "Regression tests", "They find a break after a change of engine, template or pack. They do not rank good models."),
    "evaluating": ("In evaluation", "In evaluation", "A campaign or a pilot is open, or a pilot ended with no decision."),
    "considered": ("Considered", "Considered, not run", "An idea with a reason, and no run yet."),
    "dropped": ("Used before", "Used before", "It ran here. New campaigns do not use it."),
    "rejected": ("Rejected", "Rejected", "Examined and left out, with the reason."),
    "cited": ("Cited only", "Cited only", "A note of this repository quotes a published score. Nothing ran here."),
}
NOT_USED = "Not used here"
STATUS = {"active": "current", "saturated": "saturated", "contaminated": "contaminated", "superseded": "superseded", "retired": "retired"}
REQUIRED = ("id", "name", "category", "url", "about", "tests", "grading", "status", "runs_locally")
SCORE = ("model", "score", "unit", "by", "url")
TODAY = ("group", "name", "draw", "asks", "size", "time", "when")  # the keys of `today` of a test: its row in the first table
TODAY_STATES = ("standard", "regression", "evaluating", "considered")


def esc(text) -> str:
    return html.escape(str(text), quote=True)


def rich(text) -> str:
    """Escaped text, with `code`, **bold** and [label](address) of the data files. An address in the repository goes to GitHub."""
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", re.sub(r"`([^`]+)`", r"<code>\1</code>", esc(text)))
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{address(m[2])}">{m[1]}</a>', out)


def address(path: str) -> str:
    return path if re.match(r"https?://|#|[\w.-]+\.html", path) else GITHUB + re.sub(r":(\d+)(-\d+)?$", r"#L\1", path)


def load(folder: Path = DATA) -> dict:
    return {n: yaml.safe_load((folder / f"{n}.yaml").read_text(encoding="utf-8")) for n in ("market", "cards", "rig")}


def value(r: dict) -> str:
    """The score with its unit: 74%, 1506 Elo, $4,967."""
    s, u = r["score"], r.get("unit") or ""
    n = f"{s:,.0f}" if isinstance(s, (int, float)) and abs(s) >= 10000 else (f"{s:g}" if isinstance(s, (int, float)) and abs(s) < 1000 else str(s))
    return n + u if u == "%" else (f"-${n[1:]}" if u == "$" and n[0] == "-" else u + n if u == "$" else f"{n} {u}".strip())


def replaced_problems(test: dict, tests: list[dict]) -> list[str]:
    """The block `replaced`, which tools/campaigns/old_tests.py reads."""
    if (block := test.get("replaced")) is None:
        return []
    out = [f"no {k}" for k in ("by", "since", "words") if not block.get(k)]
    if test["state"] in ("standard", "evaluating", "considered"):
        out.append(f"the state is {test['state']}")
    if block.get("by") and not any(t["id"] == block["by"] and t["state"] == "standard" for t in tests):
        out.append(f"{block['by']} is not a standard test")
    try:
        re.compile(block.get("words") or "")
    except re.error as error:
        out.append(f"words: {error}")
    return out


def problems(data: dict, catalog: dict, root: Path = ROOT) -> list[str]:
    out, ids = [], [b["id"] for b in data["market"]["benchmarks"]]
    out += [f"market: {i} is there twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    cats = data["market"]["categories"]
    for b in data["market"]["benchmarks"]:
        out += [f"market {b['id']}: no {k}" for k in REQUIRED if not b.get(k)]
        if b.get("category") not in cats:
            out.append(f"market {b['id']}: unknown category {b.get('category')}")
        if b.get("status") not in STATUS:
            out.append(f"market {b['id']}: unknown status {b.get('status')}")
        for r in b.get("results") or []:
            out += [f"market {b['id']}: a score has no {k}" for k in SCORE if r.get(k) in (None, "")]
            if r.get("unit") == "%" and not 0 <= float(r["score"]) <= 100:
                out.append(f"market {b['id']}: {r['score']}% is not a percentage")
    for t in data["rig"]["tests"]:
        if t["state"] not in STATES:
            out.append(f"rig {t['id']}: unknown state {t['state']}")
        out += [f"rig {t['id']}: no public benchmark {p}" for p in t.get("public") or [] if p not in ids]
        out += [f"rig {t['id']}: replaced: {p}" for p in replaced_problems(t, data["rig"]["tests"])]
        paths = list(t.get("sources") or []) + [r["source"] for r in t.get("results") or [] if r.get("source")]
        for p in paths:
            if not re.match(r"https?://", p) and not (root / re.sub(r":\d+(-\d+)?$", "", p)).exists():
                out.append(f"rig {t['id']}: no file {p}")
        if not paths:
            out.append(f"rig {t['id']}: no source")
        if t.get("table") and any(len(r) != len(t["table"]["head"]) for r in t["table"]["rows"]):
            out.append(f"rig {t['id']}: a row of the table does not have the cells of its head")
        for r in t.get("results") or []:
            out += [f"rig {t['id']}: {k} {r[k]} is not in the catalog of stacks.yaml" for k, ids_ in (("weights", catalog["weights"]), ("lora", catalog["lora"])) if r.get(k) and r[k] not in ids_]
    groups, used = data["rig"]["page"]["today"]["groups"], []
    for t in data["rig"]["tests"]:
        if row := t.get("today"):
            out += [f"rig {t['id']}: today has no {k}" for k in TODAY if not row.get(k)]
            if row.get("group") not in groups:
                out.append(f"rig {t['id']}: unknown group {row.get('group')}")
            if row.get("draw") not in DRAWINGS:
                out.append(f"rig {t['id']}: unknown drawing {row.get('draw')}")
            if t["state"] not in TODAY_STATES:
                out.append(f"rig {t['id']}: is in the table of today with the state {t['state']}")
            used.append(row.get("group"))
    out += [f"rig page: no test in the group {g}" for g in groups if g not in used]
    for c in data["rig"].get("cited") or []:
        out += [f"rig cited: no public benchmark {p}" for p in c["public"] if p not in ids]
        if not (root / re.sub(r":\d+(-\d+)?$", "", c["source"])).exists():
            out.append(f"rig cited: no file {c['source']}")
    columns = [m["id"] for m in data["cards"]["models"]]
    for r in data["cards"]["rows"]:
        out += [f"cards {r['benchmark']}: unknown model {m}" for m in r["scores"] if m not in columns]
        if r.get("id") and r["id"] not in ids:
            out.append(f"cards {r['benchmark']}: no benchmark {r['id']}")
    return out


def states(data: dict) -> dict[str, str]:
    """The strongest state per public benchmark, in the order of STATES."""
    order, out = list(STATES), {}
    for t in data["rig"]["tests"]:
        for p in t.get("public") or []:
            if p not in out or order.index(t["state"]) < order.index(out[p]):
                out[p] = t["state"]
    for c in data["rig"].get("cited") or []:
        for p in c["public"]:
            out.setdefault(p, "cited")
    return out


def is_local(model: str, data: dict) -> bool:
    return any(re.search(p, model, re.I) for p in data["market"]["local_models"])


def best(rows: list[dict]) -> dict | None:
    return max((r for r in rows if isinstance(r["score"], (int, float))), key=lambda r: r["score"], default=None)


def lowest(rows: list[dict]) -> dict | None:
    return min((r for r in rows if isinstance(r["score"], (int, float))), key=lambda r: r["score"], default=None)


def state_chip(state: str | None) -> str:
    return f'<span class="st st-{state or "none"}">{STATES[state][0] if state else NOT_USED}</span>'


def today_row(t: dict, sites: dict) -> str:
    """One row of the first table. The state comes from the test, so the row and the card always agree."""
    r = t["today"]
    public = next((p for p in t.get("public") or [] if p in sites), None)
    site = f'<a class="site" href="{esc(sites[public])}">Official site</a>' if public else ""
    limit = f'<small>{rich(r["limit"])}</small>' if r.get("limit") else ""
    return (f'<tr><td class="pic">{drawing(r["draw"])}</td><th scope="row"><a class="name" href="#rig-{t["id"]}">{esc(r["name"])}</a>{site}</th>'
            f'<td class="asks">{rich(r["asks"])}{limit}</td><td class="size"><b>{esc(r["time"])}</b>{esc(r["size"])}</td><td class="when">{state_chip(t["state"])}{esc(r["when"])}</td></tr>')


def today(data: dict) -> str:
    sites = {b["id"]: b["url"] for b in data["market"]["benchmarks"]}
    body = ""
    for group in data["rig"]["page"]["today"]["groups"]:
        rows = [today_row(t, sites) for t in data["rig"]["tests"] if (t.get("today") or {}).get("group") == group]
        body += f'<tbody><tr class="grp"><th colspan="5" scope="rowgroup">{esc(group)}</th></tr>{"".join(rows)}</tbody>'
    return ('<div class="today"><table><thead><tr><th colspan="2">Test</th><th>Question that it answers</th><th>Time and size</th><th>When it runs</th></tr></thead>'
            f'{body}</table></div>')


def room_rows(data: dict) -> list[dict]:
    """One row per current benchmark with a percentage for a local model: the best published score, the best local one, and our own."""
    own = {}
    for t in data["rig"]["tests"]:
        if t.get("room"):
            for p in t["public"]:
                own.setdefault(p, {**t["room"], "test": t["name"]})
    out = []
    for b in data["market"]["benchmarks"]:
        pct = [r for r in b.get("results") or [] if r["unit"] == "%"]
        local = best([r for r in pct if is_local(r["model"], data)])
        old = b["status"] in ("superseded", "retired", "contaminated") and b["id"] not in own
        if b.get("room") is False or b.get("lower_is_better") or not local or old:
            continue
        out.append({"b": b, "top": best(pct), "local": local, "own": own.get(b["id"])})
    return sorted(out, key=lambda r: (r["local"]["score"], r["b"]["name"]))


def room_row(r: dict, state: str | None) -> str:
    b, top, local, own = r["b"], r["top"], r["local"], r["own"]
    marks = [f'<i class="gap" style="left:{local["score"]:g}%"></i>', f'<i class="m m-top" style="left:{top["score"]:g}%" title="Highest score read: {esc(top["model"])}, {value(top)}"></i>']
    if local is not top:
        marks.append(f'<i class="m m-local" style="left:{local["score"]:g}%" title="Highest score read for a local model: {esc(local["model"])}, {value(local)}"></i>')
    if own:
        marks.append(f'<i class="m m-own" style="left:{own["pct"]:g}%" title="Measured here, {esc(own["test"])}: {esc(own["model"])}, {own["pct"]:g}%"></i>')
    text = f'{top["score"]:g}' + (f' <span class="t-local">{local["score"]:g}</span>' if local is not top else ' <span class="t-local">same</span>') + (f' <span class="t-own">{own["pct"]:g}</span>' if own else "")
    return (f'<div class="room-row" data-state="{state or "none"}"><a href="#{b["id"]}">{esc(b.get("short") or b["name"])}</a>'
            f'<span class="room-track">{"".join(marks)}</span><span class="room-num">{text}</span></div>')


def room(data: dict) -> str:
    st = states(data)
    rows, body = room_rows(data), ""
    for kinds, head in ((("yes", "partly"), "This machine can run it, completely or in part"), (("no",), "Private or paid: only the publisher can run it")):
        part = [room_row(r, st.get(r["b"]["id"])) for r in rows if r["b"]["runs_locally"] in kinds]
        if part:
            body += f'<h3>{head} <small>{len(part)}</small></h3>{"".join(part)}'
    axis = "".join(f'<span style="left:{x}%">{x}{"%" if x == 100 else ""}</span>' for x in (0, 25, 50, 75, 100))
    return ('<ul class="room-key"><li><i class="m m-top"></i>Highest score read, any model</li><li><i class="m m-local"></i>Highest score read, a model that ran on this machine</li>'
            '<li><i class="m m-own"></i>Measured here, with our variation of the test</li><li><i class="gap-key"></i>Room above the local model</li></ul>'
            f'<div class="room">{body}<div class="room-row room-axis"><span></span><span class="room-track">{axis}</span><span></span></div></div>')


def result_table(rows: list[dict], caption: str = "") -> str:
    head = "<thead><tr><th>Model</th><th>Engine and effort</th><th class=\"num\">Score</th><th>When</th><th>Source</th></tr></thead>"
    body = []
    for r in rows:
        note = f"<small>{rich(r['note'])}</small>" if r.get("note") else ""
        setup = ", ".join(x for x in (r.get("engine"), f"effort {r['effort']}" if r.get("effort") else "") if x)
        body.append(f'<tr><td>{rich(r["model"])}{note}</td><td>{rich(setup)}</td><td class="num">{esc(r["score"])}</td><td class="when">{esc(r.get("date") or "not recorded")}</td>'
                    f'<td><a href="{address(r["source"])}">{esc(r["source"].split("/")[1] if r["source"].startswith("bench/") else r["source"].split("/")[-1])}</a></td></tr>')
    return f'<div class="tbl-scroll"><table>{f"<caption>{esc(caption)}</caption>" if caption else ""}{head}<tbody>{"".join(body)}</tbody></table></div>'


def detail_table(t: dict) -> str:
    """A table of one test: `table` of rig.yaml, with caption, head and rows. The columns after the second one hold numbers."""
    cells = lambda row, tag: "".join(f'<{tag}{" class=num" if i > 1 else ""}>{rich(c)}</{tag}>' for i, c in enumerate(row))
    body = "".join(f"<tr>{cells(r, 'td')}</tr>" for r in t["rows"])
    return f'<div class="tbl-scroll"><table><caption>{rich(t["caption"])}</caption><thead><tr>{cells(t["head"], "th")}</tr></thead><tbody>{body}</tbody></table></div>'


def test_card(t: dict, names: dict) -> str:
    public = ", ".join(f'<a href="#{p}">{esc(names[p])}</a>' for p in t.get("public") or [])
    facts = [("Tests", t.get("tests")), ("Our variation", t.get("variation")), *(t.get("details") or []), ("Why this state", t.get("reason")), ("Known problems", t.get("problems"))]
    dl = "".join(f"<dt>{k}</dt><dd>{rich(v)}</dd>" for k, v in facts if v)
    dl += f"<dt>Public benchmark</dt><dd>{public}</dd>" if public else "<dt>Public benchmark</dt><dd>none, written here</dd>"
    src = "".join(f'<li><a href="{address(s)}">{esc(s)}</a></li>' for s in t.get("sources") or [])
    used = "" if not t.get("used") else f'<span class="used">{esc(t["used"])}</span>'
    line = f'<span class="line">{rich(t["line"])}</span>' if t.get("line") else ""
    return (f'<details class="t" id="rig-{t["id"]}"><summary><b>{esc(t["name"])}</b>{used}{line}</summary><div class="body"><dl class="kv">{dl}</dl>'
            + (result_table(t["results"]) if t.get("results") else "") + (detail_table(t["table"]) if t.get("table") else "") + (f'<ul class="sources">{src}</ul>' if src else "") + "</div></details>")


def rig(data: dict) -> str:
    names = {b["id"]: b["name"] for b in data["market"]["benchmarks"]}
    out = []
    for state, (_, heading, text) in STATES.items():
        tests = [t for t in data["rig"]["tests"] if t["state"] == state]
        if tests:
            out.append(f'<div class="group"><h3 id="state-{state}"><i class="sq st-{state}"></i>{heading} <small>{len(tests)}</small></h3><p class="s-note">{text}</p>{"".join(test_card(t, names) for t in tests)}</div>')
    return "".join(out)


def cards(data: dict) -> str:
    models = data["cards"]["models"]
    head = "".join(f'<th class="num"><a href="{esc(m["url"])}">{esc(m["name"])}</a><small>{esc(m.get("note") or "")}</small></th>' for m in models)
    body = []
    for r in data["cards"]["rows"]:
        name = f'<a href="#{r["id"]}">{esc(r["benchmark"])}</a>' if r.get("id") else esc(r["benchmark"])
        cells = "".join(f'<td class="num">{r["scores"][m["id"]] if m["id"] in r["scores"] else "<span class=na>–</span>"}</td>' for m in models)
        note = f"<small>{rich(r['note'])}</small>" if r.get("note") else ""
        body.append(f'<tr><th scope="row">{name}{note}</th>{cells}</tr>')
    return f'<div class="tbl-scroll wide"><table class="cards-tbl"><thead><tr><th>Benchmark, in the version of the card</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def score_table(b: dict, data: dict) -> str:
    rows = sorted(b.get("results") or [], key=lambda r: -r["score"] if isinstance(r["score"], (int, float)) else 0)
    if b.get("lower_is_better"):
        rows.reverse()
    if not rows:
        return '<p class="none">No published score that this survey could read at its source.</p>'
    units = [u for u in dict.fromkeys(r["unit"] for r in rows)]
    body = "".join(
        f'<tr{" class=local" if is_local(r["model"], data) else ""}><td>{esc(r["model"])}</td><td class="num">{esc(value(r))}</td><td>{esc(r.get("setup") or "")}</td>'
        f'<td>{esc(r["by"])}</td><td><a href="{esc(r["url"])}">{esc(r.get("as_of") or "source")}</a></td></tr>'
        for u in units for r in rows if r["unit"] == u)
    note = " Lower is better." if b.get("lower_is_better") else ""
    return (f'<div class="tbl-scroll"><table class="scores"><caption>Published scores.{note} A row with a mark is a model that ran on this machine.</caption><thead><tr><th>Model</th><th class="num">Score</th>'
            f'<th>Setup</th><th>Published by</th><th>Read at, as of</th></tr></thead><tbody>{body}</tbody></table></div>')


def entry(b: dict, data: dict, st: dict) -> str:
    state = st.get(b["id"])
    top = (lowest if b.get("lower_is_better") else best)([r for r in b.get("results") or [] if r["unit"] == (b.get("results") or [{}])[0].get("unit")])
    head = f'<span class="top"><b>{esc(value(top))}</b> {esc(top["model"])}</span>' if top else '<span class="top none">no score read</span>'
    ours = [t for t in data["rig"]["tests"] if b["id"] in (t.get("public") or [])]
    here = "; ".join(f'<a href="#rig-{t["id"]}">{esc(t["name"])}</a> ({STATES[t["state"]][0].lower()})' for t in ours) or "; ".join(f'Cited only, in <a href="{address(c["source"])}">{esc(c["source"].split(":")[0])}</a>' for c in data["rig"].get("cited") or [] if b["id"] in c["public"]) or "Not used and not considered so far."
    local = f'{b["runs_locally"]}{": " + b["local_note"] if b.get("local_note") else ""}'
    state_text = STATUS[b["status"]].capitalize() + (f'. {b["status_note"]}' if b.get("status_note") else "")
    more = f' <a href="{esc(b["status_url"])}">Source</a>' if b.get("status_url") else ""
    facts = [("Size", esc(b.get("size") or "not stated")), ("Graded by", rich(b["grading"])), ("Market state", rich(state_text) + more),
             ("Runs on a local model", rich(local)), ("Limits", rich(b["limits"]) if b.get("limits") else ""), ("License", esc(b["license"]) if b.get("license") else ""), ("In this repository", here)]
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts if v)
    links = f'<a href="{esc(b["url"])}">Site</a>' + (f', <a href="{esc(b["paper"])}">paper</a>' if b.get("paper") else "")
    made = ", ".join(esc(x) for x in (b.get("maker"), b.get("released")) if x)
    words = " ".join([b["name"], b.get("maker") or "", b["about"], b["tests"], b["category"]] + [r["model"] for r in b.get("results") or []]).lower()
    return (f'<details class="b" id="{b["id"]}" data-state="{state or "none"}" data-status="{b["status"]}" data-words="{esc(words)}"><summary>'
            f'<span class="n"><b>{esc(b["name"])}</b><span class="chips">{state_chip(state) if state else ""}{f"""<span class="mk mk-{b["status"]}">{STATUS[b["status"]]}</span>""" if b["status"] != "active" else ""}</span></span>'
            f'<span class="d">{rich(b["tests"])}</span>{head}</summary><div class="body"><p>{rich(b["about"])}</p><p class="by">{made}{". " if made else ""}{links}</p><dl class="kv">{dl}</dl>{score_table(b, data)}</div></details>')


def catalog(data: dict) -> str:
    st, out = states(data), []
    for name, text in data["market"]["categories"].items():
        rows = [b for b in data["market"]["benchmarks"] if b["category"] == name]
        slug = re.sub(r"\W+", "-", name.lower())
        out.append(f'<section class="cat" id="cat-{slug}"><h3>{esc(name)} <small>{len(rows)}</small></h3><p class="s-note">{rich(text)}</p>{"".join(entry(b, data, st) for b in rows)}</section>')
    return "".join(out)


def filters(data: dict) -> str:
    st = states(data)
    used = [s for s in STATES if s in st.values()]
    here = "".join(f'<option value="{s}">{STATES[s][0]}</option>' for s in used)
    market = "".join(f'<option value="{k}">{v.capitalize()}</option>' for k, v in STATUS.items() if any(b["status"] == k for b in data["market"]["benchmarks"]))
    return ('<form class="filters" id="filters" hidden><label>Search <input type="search" id="q" placeholder="name, skill or model"></label>'
            f'<label>Here <select id="fs"><option value="">all</option>{here}<option value="none">{NOT_USED}</option></select></label>'
            f'<label>Market state <select id="fm"><option value="">all</option>{market}</select></label><output id="count"></output></form>')


CSS = drivers.CSS + """
.answer{margin:0 0 24px; padding:0; list-style:none; display:grid; gap:10px; max-width:80ch}
main .answer li{margin:0; max-width:none; padding-left:16px; border-left:3px solid var(--base)}
.st,.mk{display:inline-block; font-size:0.82rem; line-height:1.3; padding:2px 8px; border-radius:4px; white-space:nowrap; border:1px solid var(--k); color:var(--ink)}
.st{background:color-mix(in srgb,var(--k) 16%,var(--surface))}
.mk{--k:var(--base); color:var(--ink-2); border-style:dashed}
.st-standard{--k:var(--good)} .st-regression{--k:var(--c1)} .st-evaluating{--k:var(--c2)} .st-considered{--k:var(--c3)} .st-dropped{--k:var(--k0)} .st-rejected{--k:var(--crit)} .st-cited{--k:var(--base)} .st-none{--k:var(--base)}
.today{margin-top:14px; border:1px solid var(--border); border-radius:10px; background:var(--surface); overflow:hidden}
.today table{width:100%; border-collapse:collapse; font-size:0.9rem}
.today th,.today td{padding:9px 12px; text-align:left; vertical-align:middle; border:0; border-top:1px solid var(--border)}
.today thead th{border-top:0; font-size:0.82rem; font-weight:500; color:var(--ink-2)}
.today tr.grp th{padding:7px 14px; background:var(--surface-2); font-size:0.84rem; font-weight:600; color:var(--ink)}
.today td.pic{width:126px; padding-right:0}
.today th[scope=row]{width:19%; font-weight:600}
.today .name{color:var(--ink); text-underline-offset:3px}
.today .site{display:block; margin-top:3px; font-size:0.82rem; font-weight:400; color:var(--ink-2)}
.today small{display:block; margin-top:3px; font-size:0.82rem; color:var(--ink-2)}
.today .size{width:18%; color:var(--ink-2)} .today .size b{display:block; font-weight:600; color:var(--ink)}
.today .when{width:19%} .today .when .st{display:block; width:fit-content; margin-bottom:4px}
.draw{display:block; width:112px; height:64px}
.draw *{vector-effect:non-scaling-stroke}
.draw .l,.draw .a{fill:none; stroke:var(--base); stroke-width:1.5; stroke-linecap:round; stroke-linejoin:round}
.draw .a{stroke:var(--accent); stroke-width:2.4}
.draw .f{fill:var(--surface-2); stroke:var(--base); stroke-width:1.2}
.draw .t{fill:var(--base); opacity:.55} .draw .af{fill:var(--accent)} .draw .as{fill:var(--accent); opacity:.4}
.draw .tx{font:600 27px var(--sans); fill:var(--base)} .draw .ax{fill:var(--accent)}
i.sq{display:inline-block; width:11px; height:11px; border-radius:3px; background:var(--k); margin-right:8px}
main h3 small{font-weight:400; color:var(--ink-2)}

.room-key{list-style:none; display:flex; flex-wrap:wrap; gap:6px 22px; margin:0 0 14px; padding:0; font-size:0.82rem; color:var(--ink-2)}
.room-key li{display:inline-flex; align-items:center; gap:8px}
.room-key .m{position:static; margin:0; flex:none}
.gap-key{width:26px; height:8px; flex:none; background:var(--accent-soft)}
.room{background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:14px 16px 8px}
main .room h3{margin:16px 0 6px; padding:0; border:0; font-size:0.92rem} main .room h3:first-child{margin-top:0}
.room-row{display:grid; grid-template-columns:minmax(150px,260px) 1fr 128px; gap:12px; align-items:center; min-height:23px; font-size:0.82rem}
.room-row a{color:var(--ink); text-decoration:none; text-align:right; overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
.room-row a:hover{text-decoration:underline}
.room-track{position:relative; height:8px; background:var(--surface-2)}
.room-track .gap{position:absolute; top:0; bottom:0; right:0; background:var(--accent-soft)}
.m{position:absolute; top:50%; width:11px; height:11px; margin:-5.5px 0 0 -5.5px; box-shadow:0 0 0 2px var(--surface)}
.m-top{background:var(--ink); border-radius:50%}
.m-local{background:var(--c2); transform:rotate(45deg); width:9px; height:9px; margin:-4.5px 0 0 -4.5px}
.m-own{background:var(--good); border-radius:2px; width:6px; height:17px; margin:-8.5px 0 0 -3px}
.room-num{font-variant-numeric:tabular-nums; white-space:nowrap; color:var(--ink)}
.room-num span::before{content:""; display:inline-block; width:7px; height:7px; margin:0 4px 1px 6px}
.t-local::before{background:var(--c2); transform:rotate(45deg)} .t-own::before{background:var(--good)}
.room-axis .room-track{background:none; height:20px; color:var(--ink-2); font-size:0.82rem}
.room-axis .room-track span{position:absolute; transform:translateX(-50%)}

main details{font-size:1rem; background:var(--surface); border:1px solid var(--border); border-radius:6px; margin-top:6px}
main summary{cursor:pointer; list-style:none; padding:10px 14px; color:var(--ink)}
summary::-webkit-details-marker{display:none}
summary:hover{background:var(--surface-2)}
details.t summary{display:flex; flex-wrap:wrap; gap:2px 14px; align-items:baseline}
details.t .used{color:var(--ink-2); font-size:0.8rem}
details.t .line{flex-basis:100%; color:var(--ink-2); font-size:0.88rem; max-width:96ch}
details.b summary{display:grid; grid-template-columns:minmax(170px,1fr) minmax(0,2.1fr) minmax(150px,0.95fr); gap:4px 18px; align-items:start}
details.b .n b{display:block; line-height:1.3}
.chips{display:flex; flex-wrap:wrap; gap:4px; margin-top:4px} .chips:empty{display:none}
details.b .d{color:var(--ink-2); font-size:0.86rem}
details.b .top{font-size:0.82rem; color:var(--ink-2); overflow-wrap:anywhere} .top b{display:block; font-size:1rem; color:var(--ink); font-variant-numeric:tabular-nums}
details.b .top.none,.none{color:var(--ink-2)}
.body{padding:2px 14px 14px; border-top:1px solid var(--border)}
.body>p{max-width:80ch; margin:10px 0 0; font-size:0.92rem} .body .by{font-size:0.84rem; color:var(--ink-2)}
.body dl.kv dd{max-width:88ch}
.body .tbl-scroll table{min-width:560px} .body td.when{white-space:nowrap}
caption{caption-side:top; text-align:left; padding:8px 11px 4px; font-size:0.82rem; color:var(--ink-2)}
.body td small{display:block; color:var(--ink-2); font-size:0.82rem}
tr.local td:first-child{font-weight:600; box-shadow:inset 3px 0 0 var(--c2)}
.cards-tbl th[scope=row]{position:sticky; left:0; background:var(--surface); font-weight:500; min-width:210px; border-right:1px solid var(--border)}
.cards-tbl th small{display:block; color:var(--ink-2); font-weight:400; font-size:0.82rem}
.cards-tbl thead th:first-child{position:sticky; left:0; background:var(--surface); z-index:1}
.cards-tbl .na{font-style:normal}
.filters{position:sticky; top:0; z-index:4; display:flex; flex-wrap:wrap; gap:8px 16px; align-items:end; padding:10px 0; background:var(--plane); border-bottom:1px solid var(--border)}
.filters[hidden]{display:none}
.filters label{font-size:0.82rem; color:var(--ink-2); display:grid; gap:3px}
.filters input,.filters select{font:inherit; font-size:0.88rem; color:var(--ink); background:var(--surface); border:1px solid var(--base); border-radius:6px; padding:6px 9px; min-width:0}
.filters input{width:240px}
.filters output{font-size:0.84rem; color:var(--ink-2); padding-bottom:7px}
.filters :focus-visible{outline:2px solid var(--accent); outline-offset:1px}
[hidden]{display:none!important}
main section.cat{margin-top:20px; padding:0; border:0}
/* An address opens an entry below the search bar, and below the contents bar of a narrow window. */
main details[id],main section.cat{scroll-margin-top:90px}
@media (max-width:1039.98px){.filters{top:48px} .js main details[id],.js main section.cat{scroll-margin-top:136px}}
@media (max-width:760px){
  .room-row{grid-template-columns:1fr auto; gap:3px 10px; margin-bottom:9px} .room-row a{text-align:left} .room-track{grid-column:1/-1; order:3} .room-axis span:first-child,.room-axis>span:last-child{display:none}
  .today thead{display:none} .today table,.today tbody{display:block}
  .today tr{display:grid; grid-template-columns:112px minmax(0,1fr); gap:4px 14px; padding:14px; border-top:1px solid var(--border)}
  .today tr.grp{display:block; padding:0} .today tr.grp th{display:block} .today tr:not(.grp)>*{display:block; width:auto; padding:0; border:0}
  .today .asks,.today .size,.today .when{grid-column:1/-1} .today th[scope=row]{align-self:center} .today .size b{display:inline; margin-right:8px}
  .today .when .st{display:inline-block; margin:0 8px 0 0}
  details.b summary{grid-template-columns:1fr} .filters{position:static} .filters input{width:100%} .filters label:first-child{flex-basis:100%}
  .js main details[id],.js main section.cat{scroll-margin-top:62px}
  dl.kv{grid-template-columns:1fr} dl.kv dt{margin-top:5px}
}
"""
SCRIPT = """<script>
(function(){
  var f=document.getElementById('filters'),q=document.getElementById('q'),s=document.getElementById('fs'),m=document.getElementById('fm'),n=document.getElementById('count'),rows=[].slice.call(document.querySelectorAll('details.b'));
  function run(){
    var w=q.value.toLowerCase().split(/\\s+/).filter(Boolean),c=0;
    rows.forEach(function(r){
      var ok=(!s.value||r.dataset.state===s.value)&&(!m.value||r.dataset.status===m.value)&&w.every(function(x){return r.dataset.words.indexOf(x)>-1});
      r.hidden=!ok;c+=ok?1:0});
    document.querySelectorAll('section.cat').forEach(function(x){x.hidden=!x.querySelector('details.b:not([hidden])')});
    n.textContent=c?c+' of '+rows.length+' benchmarks':'No benchmark matches. Clear a filter.';
  }
  f.hidden=false;f.addEventListener('input',run);f.addEventListener('submit',function(e){e.preventDefault()});run();
  function open(){var t=location.hash.length>1&&document.getElementById(decodeURIComponent(location.hash.slice(1)));if(!t||t.tagName!=='DETAILS')return;if(t.hidden){q.value='';s.value='';m.value='';run()}t.open=true;t.scrollIntoView()}
  addEventListener('hashchange',open);open();
})();
</script>"""


def render(data: dict, stacks: dict) -> str:
    text = data["rig"]["page"]
    answer = "".join(f"<li>{rich(x)}</li>" for x in text["answer"])
    method = "".join(f"<li>{rich(x)}</li>" for x in text["method"])
    note = {k: rich(v) for k, v in text["notes"].items()}
    counts = {"n": len(data["market"]["benchmarks"]), "scores": f'{sum(len(b.get("results") or []) for b in data["market"]["benchmarks"]):,}', "tests": len(data["rig"]["tests"])}
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>{CSS}</style>
</head>
<body>
<!-- Generated by tools/reports/atlas.py from tools/reports/atlas/. Do not edit by hand. -->
<main>
<p class="lead">{rich(text['sub']).format(**counts)}</p>
<section id="today" data-toc="Tests today"><h2>{esc(text['today']['head'])}</h2><p class="s-note">{rich(text['today']['note'])}</p>{today(data)}<p class="foot-note">{rich(text['today']['others'])}</p></section>
<section id="findings" data-toc="Findings"><h2>{esc(text['heads']['findings'])}</h2><ul class="answer">{answer}</ul></section>
<section id="room" data-toc="Room left"><h2>{esc(text['heads']['room'])}</h2><p class="s-note">{note['room']}</p>{room(data)}</section>
<section id="here" data-toc="Our tests"><h2>{esc(text['heads']['here'])}</h2><p class="s-note">{note['here']}</p>{rig(data)}</section>
<section id="cards" data-toc="Model cards"><h2>{esc(text['heads']['cards'])}</h2><p class="s-note">{note['cards']}</p>{cards(data)}</section>
<section id="market" data-toc="All benchmarks"><h2>{esc(text['heads']['market'])}</h2><p class="s-note">{note['market']}</p>{filters(data)}{catalog(data)}</section>
<section id="method" data-toc="Method"><h2>How the numbers were collected</h2><ul class="links">{method}</ul></section>
<footer>Survey of {esc(text['date'])}. Data: <a href="{GITHUB}tools/reports/atlas/market.yaml">market</a>, <a href="{GITHUB}tools/reports/atlas/cards.yaml">model cards</a>, <a href="{GITHUB}tools/reports/atlas/rig.yaml">this repository</a>.</footer>
</main>
{SCRIPT}
</body>
</html>
"""
    return page_frame.render(stack.render(doc, stacks["pages"][PAGE], stacks["catalog"]), PAGE, page_frame.load(), True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--check", action="store_true", help="write nothing; fail when the data is wrong or the page is stale")
    a = p.parse_args(argv)
    data = load()
    stacks = stack.load()
    if errors := problems(data, stacks["catalog"]):
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 1
    page, doc = ROOT / "reports" / PAGE, render(data, stacks)
    old = page.read_text(encoding="utf-8") if page.exists() else ""
    if a.check and old != doc:
        print(f"error: {PAGE} is stale; run: uv run tools/reports/atlas.py", file=sys.stderr)
        return 1
    if not a.check:
        page.write_text(doc, encoding="utf-8")
    print(f"{len(data['market']['benchmarks'])} benchmarks, {len(data['rig']['tests'])} tests of this repository, page {'current' if old == doc else 'updated'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
