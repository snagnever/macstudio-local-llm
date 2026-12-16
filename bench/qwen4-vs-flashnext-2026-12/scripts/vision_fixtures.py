"""Generate the vision fixtures: 6 receipts and 2 page sketches, as HTML, rendered to PNG, with a truth file.

usage: vision_fixtures.py --out D [--seed 1209] [--html-only]

Files in D: receipt-1..6.{html,png}, sketch-1..2.{html,png}, truth.json:
  {"seed": n,
   "receipts": [{"id", "image", "store", "date", "items": [{"name", "price"}], "total"}],
   "sketches": [{"id", "image", "elements": [label, ...]}]}
Prices are dollars with two decimals; total is the exact sum of the item prices. Everything derives from the
seed (random.Random), so a rerun writes identical files. The PNGs come from headless Chrome ($SVGBENCH_CHROME,
--screenshot). --html-only writes the HTML and truth.json without Chrome (the tests use that).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import random
import subprocess
import sys
from pathlib import Path

CHROME = os.environ.get("SVGBENCH_CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
STORES = ["Maple Street Market", "Blue Harbor Cafe", "Northside Hardware", "Corner Bakery 24", "Green Leaf Grocers",
          "Sunrise Pharmacy", "Riverbend Books", "Old Mill Diner"]
ITEMS = ["Whole milk 1L", "Sourdough loaf", "Free-range eggs x12", "Basmati rice 2kg", "Olive oil 500ml",
         "Cheddar block", "Bananas 1kg", "Coffee beans 250g", "Sparkling water", "Dish soap", "Paper towels",
         "Tomato sauce", "Greek yogurt", "Dark chocolate", "Orange juice", "Pasta 500g", "AA batteries x4",
         "Notebook A5", "Green tea 20 bags", "Granola bar"]
N_RECEIPTS = 6
SKETCHES = [
    {"id": "sketch-1", "boxes": [("Header", 10, 10, 780, 70), ("Logo", 20, 20, 120, 50), ("Search", 300, 25, 300, 40),
                                 ("Card", 10, 100, 250, 220), ("Card", 275, 100, 250, 220),
                                 ("Card", 540, 100, 250, 220), ("Footer", 10, 340, 780, 80)]},
    {"id": "sketch-2", "boxes": [("Navbar", 10, 10, 780, 50), ("Sidebar", 10, 75, 180, 330),
                                 ("Main content", 205, 75, 585, 230), ("Button", 205, 320, 160, 50),
                                 ("Footer", 10, 420, 780, 60)]},
]
RECEIPT_CSS = ("body{margin:0;background:#fff}.r{width:360px;margin:12px auto;padding:16px;font:15px/1.5 "
               "'Courier New',monospace;color:#111;background:#fdfdf8;border:1px solid #ccc}"
               ".c{text-align:center}.row{display:flex;justify-content:space-between}"
               "hr{border:0;border-top:1px dashed #555}.t{font-weight:bold;font-size:17px}")
SKETCH_CSS = ("body{margin:0;background:#fff;font:600 16px sans-serif}.w{position:relative;width:800px;height:500px}"
              ".b{position:absolute;box-sizing:border-box;border:3px dashed #222;display:flex;align-items:center;"
              "justify-content:center;background:#f4f4f4}")


def make_receipts(seed: int) -> list:
    rng = random.Random(seed)
    out = []
    for i in range(1, N_RECEIPTS + 1):
        items = []
        for name in rng.sample(ITEMS, rng.randint(3, 7)):
            items.append({"name": name, "price": rng.randint(99, 3499) / 100})
        total_cents = sum(round(it["price"] * 100) for it in items)
        out.append({"id": f"receipt-{i}", "image": f"receipt-{i}.png", "store": rng.choice(STORES),
                    "date": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}", "items": items,
                    "total": total_cents / 100})
    return out


def receipt_html(r: dict) -> str:
    rows = "".join(f'<div class="row"><span>{html.escape(it["name"])}</span><span>{it["price"]:.2f}</span></div>'
                   for it in r["items"])
    return (f'<!doctype html><meta charset="utf-8"><style>{RECEIPT_CSS}</style><div class="r">'
            f'<div class="c t">{html.escape(r["store"])}</div><div class="c">{r["date"]}</div><hr>{rows}<hr>'
            f'<div class="row t"><span>TOTAL</span><span>{r["total"]:.2f}</span></div>'
            f'<div class="c">Thank you</div></div>')


def sketch_html(s: dict) -> str:
    boxes = "".join(f'<div class="b" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                    f'{html.escape(label)}</div>' for label, x, y, w, h in s["boxes"])
    return f'<!doctype html><meta charset="utf-8"><style>{SKETCH_CSS}</style><div class="w">{boxes}</div>'


RECEIPT_W = 520


def render(html_path: Path, png_path: Path, width: int, height: int) -> None:
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    f"--window-size={width},{height}", f"--screenshot={png_path}", "file://" + str(html_path.resolve())],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)


def generate(out: Path, seed: int = 1209, html_only: bool = False) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    receipts = make_receipts(seed)
    for r in receipts:
        (out / f"{r['id']}.html").write_text(receipt_html(r))
        if not html_only:
            # 520 px: --headless=new lays the page out at least 500 px wide; a narrower window cuts the centered
            # receipt on the right (2026-12-09 smoke: every price lost its last digit).
            render(out / f"{r['id']}.html", out / r["image"], RECEIPT_W, 220 + 26 * len(r["items"]))
    sketches = []
    for s in SKETCHES:
        (out / f"{s['id']}.html").write_text(sketch_html(s))
        if not html_only:
            render(out / f"{s['id']}.html", out / f"{s['id']}.png", 800, 500)
        sketches.append({"id": s["id"], "image": f"{s['id']}.png", "elements": [b[0] for b in s["boxes"]]})
    truth = {"seed": seed, "receipts": [{k: r[k] for k in ("id", "image", "store", "date", "items", "total")}
                                        for r in receipts], "sketches": sketches}
    (out / "truth.json").write_text(json.dumps(truth, indent=1) + "\n")
    return truth


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--seed", type=int, default=1209)
    ap.add_argument("--html-only", action="store_true")
    a = ap.parse_args(argv)
    try:
        truth = generate(a.out, a.seed, a.html_only)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"vision_fixtures: {exc}", file=sys.stderr)
        return 2
    print(f"{len(truth['receipts'])} receipts, {len(truth['sketches'])} sketches -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
