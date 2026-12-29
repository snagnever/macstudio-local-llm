"""Charts for the pages of reports/, as HTML and inline SVG with no script and no library.

A chart takes its colors from the page: an element with a class such as `k1` sets `--k`, the color of its series.
The page defines those classes, `--surface`, `--ink-2`, `--muted`, `--grid` and `--baseline`.
The text of a chart is escaped here, except a `label`, which is HTML that the caller wrote.
Every value that a chart shows is also in the table that the page puts below it.
"""
from __future__ import annotations

import html
import math

CSS = """figure.chart{margin:0; padding:12px 14px 14px; background:var(--surface); border:1px solid var(--border); border-radius:10px; min-width:0}
figure.chart figcaption{font-size:0.82rem; font-weight:600; margin:0 0 10px; line-height:1.3}
figure.chart figcaption small{display:block; font-weight:400; color:var(--ink-2); font-size:0.82rem; margin-top:2px}
.charts{display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr)); gap:10px}
.bars{display:grid; grid-template-columns:max-content minmax(70px,1fr) fit-content(30ch); gap:7px 10px; align-items:center; font-size:0.82rem}
.brow,.baxis{display:contents}
.bgroup{grid-column:1/-1; margin-top:6px; font-weight:600; color:var(--ink)}
.bgroup:first-child{margin-top:0}
.bgroup small{font-weight:400; color:var(--ink-2); margin-left:6px}
.blabel{display:inline-flex; align-items:center; justify-content:flex-end; gap:6px; color:var(--ink-2); font-family:var(--mono); white-space:nowrap}
.btrack{position:relative; display:flex; gap:2px; height:14px; border-left:1px solid var(--base)}
.meter .btrack{background:var(--surface-2); border-radius:0 4px 4px 0}
.btrack i.seg{background:var(--k); min-width:1px}
.btrack i.seg:last-of-type{border-radius:0 4px 4px 0}
.btrack i.soft{background:color-mix(in srgb,var(--k) 38%,var(--surface))}
.btrack i.hatch{background:repeating-linear-gradient(135deg,color-mix(in srgb,var(--k) 38%,var(--surface)) 0 3px,color-mix(in srgb,var(--k) 75%,var(--surface)) 3px 5px)}
.btrack:hover i.seg,.btrack:hover i.dot{filter:brightness(1.12)}
.btrack em.ref{position:absolute; top:-5px; bottom:-5px; width:0; border-left:1.5px dashed var(--ink-2)}
.btrack i.whisk{position:absolute; top:6px; height:2px; background:var(--k)}
.btrack i.dot{position:absolute; top:1px; width:12px; height:12px; margin-left:-6px; border-radius:50%; background:var(--k); border:2px solid var(--surface)}
.plot .btrack{border-left:0}
.bvalue{font-variant-numeric:tabular-nums; color:var(--ink); line-height:1.3}
.bscale{position:relative; height:1.1em; font-family:var(--mono); font-size:0.7rem; color:var(--ink-2)}
.bscale span{position:absolute; top:0; transform:translateX(-50%); white-space:nowrap}
.bscale span:first-child{transform:none}
.bscale span.end{transform:translateX(-100%)}
.bscale span.at-ref{color:var(--ink-2); font-weight:600}
svg.lines{display:block; width:100%; height:auto; overflow:visible}
svg.lines text{font-family:var(--mono); font-size:10px; fill:var(--ink-2)}
svg.lines .grid{stroke:var(--grid); stroke-width:1}
svg.lines .base{stroke:var(--base); stroke-width:1}
svg.lines path.ln{fill:none; stroke:var(--k); stroke-width:2; stroke-linejoin:round; stroke-linecap:round}
svg.lines .old{opacity:0.6}
svg.lines path.ln.old{stroke-dasharray:5 4}
svg.lines .mk{fill:var(--k); stroke:var(--surface); stroke-width:2}
svg.lines .mk.hollow{fill:var(--surface); stroke:var(--k)}
svg.lines .hit{fill:transparent; stroke:none}
ul.legend{list-style:none; margin:10px 0 0; padding:0; display:flex; flex-wrap:wrap; gap:6px 18px; font-size:0.82rem; color:var(--ink-2)}
ul.legend li{display:inline-flex; align-items:center; gap:7px; margin:0; max-width:none}
ul.legend li>span:not(.slot){display:inline}
ul.legend .slot{flex:none}
ul.legend svg{flex:none; width:30px; height:12px}
@media (max-width:560px){
  .bars{grid-template-columns:1fr max-content; grid-auto-flow:row dense; gap:3px 10px}
  .blabel{justify-content:flex-start}
  .btrack,.bscale{grid-column:1/-1}
  .btrack{margin-bottom:8px}
  .baxis>span:not(.bscale){display:none}
  .bvalue{text-align:right}
}
"""
SHAPES = ("circle", "square", "diamond", "triangle")
NA = ("not recorded", "not run")


def fmt(value: float) -> str:
    return f"{value:g}"


def ticks(top: float, parts: int = 5) -> list[float]:
    """Round steps from 0 to the first step at or above `top`: the smallest round step that needs `parts` steps or fewer."""
    if top <= 0:
        return [0.0, 1.0]
    size = 10 ** math.floor(math.log10(top / parts))
    step = next(m * size for m in (1, 2, 2.5, 5, 10) if math.ceil(top / (m * size) - 1e-9) <= parts)
    return [round(step * i, 10) for i in range(math.ceil(top / step - 1e-9) + 1)]


def pct(value: float, top: float) -> str:
    return fmt(round(100 * value / top, 2)) if top else "0"


def scale(marks: list[tuple[float, str]], top: float, strong: float | None = None) -> str:
    """The row of numbers below the tracks. The mark at `strong` is the reference line."""
    spans = []
    for value, text in marks:
        names = [n for n, on in (("end", value >= top), ("at-ref", value == strong)) if on]
        spans.append(f'<span{" class=" + chr(34) + " ".join(names) + chr(34) if names else ""} style="left:{pct(value, top)}%">{html.escape(text)}</span>')
    return f'<div class="baxis"><span></span><span class="bscale">{"".join(spans)}</span><span></span></div>'


def figure(title: str, body: str, sub: str = "") -> str:
    small = f"<small>{html.escape(sub)}</small>" if sub else ""
    return f'<figure class="chart">\n<figcaption>{html.escape(title)}{small}</figcaption>\n{body}\n</figure>'


def row(label: str, cls: str, track: str, text: str, tip: str) -> str:
    na = " na" if text in NA else ""
    return (f'<div class="brow {cls}"><span class="blabel">{label}</span><span class="btrack" title="{html.escape(tip)}">{track}</span>'
            f'<span class="bvalue{na}">{html.escape(text)}</span></div>')


def bars(title: str, rows: list[dict], top: float, sub: str = "", ref: tuple[float, str] | None = None,
         marks: list[tuple[float, str]] | None = None, meter: bool = False) -> str:
    """Horizontal bars on one scale from 0 to `top`.

    A row has `label` (HTML), `cls`, `text` (the value as the record states it), `tip`, and `segs`: the parts of the bar as
    (value, class) pairs. A row with no `segs` has no bar: its `text` says why.
    A row with `group` is a heading for the rows below it, with `note` in a lighter tone. A row can have its own `top`:
    with it, each group of a chart can be a count of its own total.
    `ref` is a dashed line at a value, with its name. `meter` draws the track to `top`, for a count of a total.
    """
    line = f'<em class="ref" style="left:{pct(ref[0], top)}%"></em>' if ref else ""
    out = []
    for r in rows:
        if "group" in r:
            note = f"<small>{html.escape(r['note'])}</small>" if r.get("note") else ""
            out.append(f'<div class="bgroup">{html.escape(r["group"])}{note}</div>')
            continue
        segs = "".join(f'<i class="seg {c}" style="width:{pct(v, r.get("top", top))}%"></i>' for v, c in r.get("segs") or [] if v > 0)
        out.append(row(r["label"], r["cls"], segs + line, r["text"], r["tip"]))
    marks = list(marks or []) + ([ref] if ref else [])
    axis = scale(sorted(marks), top, ref[0] if ref else None) if marks else ""
    return figure(title, f'<div class="bars{" meter" if meter else ""}">\n' + "\n".join(out) + (f"\n{axis}" if axis else "") + "\n</div>", sub)


def intervals(title: str, rows: list[dict], ref: float = 1.0, ref_name: str = "reference", sub: str = "") -> str:
    """One point per row with its interval, against a dashed line at `ref`.

    A row has `label`, `cls`, `text`, `tip`, and `value`; `low` and `high` when the record states an interval.
    """
    # The scale ends at the next quarter after the largest value, so the line at `ref` is not at the edge.
    top = math.ceil(max([ref] + [r.get("high") or r["value"] for r in rows if r.get("value") is not None]) * 1.1 * 4) / 4
    line = f'<em class="ref" style="left:{pct(ref, top)}%"></em>'
    out = []
    for r in rows:
        track = line
        if r.get("value") is not None:
            if r.get("low") is not None:
                track += f'<i class="whisk" style="left:{pct(r["low"], top)}%;width:{pct(r["high"] - r["low"], top)}%"></i>'
            track += f'<i class="dot" style="left:{pct(r["value"], top)}%"></i>'
        out.append(row(r["label"], r["cls"], track, r["text"], r["tip"]))
    # The number at the end of the scale is left out when it is too near the number of the line to read both.
    marks = [(0, "0"), (ref, fmt(ref))] + ([(top, fmt(top))] if (top - ref) / top >= 0.3 else [])
    note = f"Dashed line: {fmt(ref)} = {ref_name}." + (f" {sub}" if sub else "")
    return figure(title, '<div class="bars plot">\n' + "\n".join(out) + "\n" + scale(marks, top, ref) + "\n</div>", note)


def marker(shape: str, x: float, y: float, cls: str, r: float = 4.5) -> str:
    """A mark of a series. The shape names the series a second time, for a reader who cannot tell two colors apart."""
    if shape == "square":
        return f'<rect class="mk {cls}" x="{x - r + 0.5:.1f}" y="{y - r + 0.5:.1f}" width="{2 * r - 1:.1f}" height="{2 * r - 1:.1f}"/>'
    if shape == "diamond":
        d = r + 1
        return f'<path class="mk {cls}" d="M{x:.1f} {y - d:.1f}L{x + d:.1f} {y:.1f}L{x:.1f} {y + d:.1f}L{x - d:.1f} {y:.1f}Z"/>'
    if shape == "triangle":
        d = r + 1
        return f'<path class="mk {cls}" d="M{x:.1f} {y - d:.1f}L{x + d:.1f} {y + d - 1:.1f}L{x - d:.1f} {y + d - 1:.1f}Z"/>'
    return f'<circle class="mk {cls}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"/>'


def series_class(s: dict) -> str:
    return " ".join(n for n, on in ((s["cls"], True), ("old", s.get("old")), ("hollow", s.get("hollow"))) if on)


def lines(title: str, unit: str, xs: list[tuple[float, str]], series: list[dict], sub: str = "") -> str:
    """One line per series over the positions of `xs`, on a value axis that starts at 0.

    A series has `cls`, `shape`, `name`, and `points`: (x, y, tip) in the order of x. `old` draws it dashed and lighter,
    `hollow` draws its marks empty.
    """
    w, h, left, right, up, down = 340, 200, 36, 10, 8, 24
    values = [y for s in series for _, y, _ in s["points"]]
    steps = ticks(max(values, default=1))
    top, far = steps[-1], max((x for x, _ in xs), default=1)

    def px(x: float) -> float:
        return left + (w - left - right) * x / far

    def py(y: float) -> float:
        return h - down - (h - up - down) * y / top

    out = [f'<svg class="lines" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(title)} by context. The table below has every value.">']
    for step in steps:
        out.append(f'<line class="{"base" if step == 0 else "grid"}" x1="{left}" x2="{w - right}" y1="{py(step):.1f}" y2="{py(step):.1f}"/>')
        out.append(f'<text x="{left - 6}" y="{py(step) + 3.5:.1f}" text-anchor="end">{fmt(step)}</text>')
    for x, label in xs:
        out.append(f'<text x="{px(x):.1f}" y="{h - 7}" text-anchor="middle">{html.escape(label)}</text>')
    # Lines below every mark, so a mark of one series is never under the line of another.
    for s in series:
        if len(s["points"]) > 1:
            path = "".join(f'{"M" if i == 0 else "L"}{px(x):.1f} {py(y):.1f}' for i, (x, y, _) in enumerate(s["points"]))
            out.append(f'<path class="ln {series_class(s)}" d="{path}"/>')
    for s in series:
        out += [marker(s["shape"], px(x), py(y), series_class(s)) for x, y, _ in s["points"]]
    for s in series:
        out += [f'<circle class="hit" cx="{px(x):.1f}" cy="{py(y):.1f}" r="11"><title>{html.escape(tip)}</title></circle>' for x, y, tip in s["points"]]
    return figure(f"{title}, {unit}" if unit else title, "\n".join(out) + "\n</svg>", sub)


def legend(series: list[dict]) -> str:
    """The key of the series of `lines`: a short line with the mark, then the name."""
    items = []
    for s in series:
        cls = series_class(s)
        key = f'<svg class="lines" viewBox="0 0 30 12" aria-hidden="true"><path class="ln {cls}" d="M1 6L29 6"/>{marker(s["shape"], 15, 6, cls, 4)}</svg>'
        items.append(f"<li>{key}<span>{s['name']}</span></li>")
    return '<ul class="legend">\n' + "\n".join(items) + "\n</ul>"
