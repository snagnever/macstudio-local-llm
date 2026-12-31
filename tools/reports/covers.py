"""Draw the abstract cover of a public page: a grid of 128 columns, one per GB of the machine, and 34 rows.

The category gives the ground, the main ink and the kind of drawing. The page gives the composition, the accent ink and
the details, from a seed. The same input always gives the same drawing. page.py calls svg(), and band() and sign() for the index.

A new composition must not look like a chart of measured data: no bars from one base line, no axes, no line of points.
"""
from __future__ import annotations

from collections.abc import Callable
from math import atan2, exp, floor, hypot, pi, sin

W, H, COLUMNS, ROWS = 1200, 630, 128, 34
CELL_W, CELL_H, ASPECT = W / COLUMNS, H / ROWS, W / H
UNIT = 0.1875  # px of one unit of the paths: a column is 50 units
EMPTY = 9  # the height of an empty cell: 1.6 px, in hundredths of a row
LOW = (0.05, False)

# Ground, main ink and three accent inks, for the light theme and then for the dark theme.
INK = {
    "speed": (("#e4ecf5", "#1f5fbf", ("#ea5a2a", "#0f2f66", "#c98a00")), ("#0d1a2c", "#4d8fe8", ("#ff7d4d", "#c9defa", "#f0b93a"))),
    "compare": (("#f7e7dc", "#c2451f", ("#27557f", "#5c1f10", "#1c7a68")), ("#27140d", "#ec7348", ("#7db4e6", "#ffd9c4", "#4fc3a9"))),
    "memory": (("#e0eee7", "#12694f", ("#d98a14", "#0a332a", "#c2482f")), ("#0b201a", "#3fae88", ("#f2ae42", "#c4eedd", "#f07a5c"))),
    "agents": (("#efe5f1", "#6a3391", ("#e0563b", "#32124c", "#1f7d86")), ("#1d1127", "#a874d6", ("#ff8264", "#e8d3f8", "#5cc3cc"))),
    "reference": (("#f6ecd2", "#a8650a", ("#23566b", "#5a3204", "#b23a2c")), ("#241a08", "#dc9a34", ("#74b9d3", "#fbe3b0", "#ef7a66"))),
}

# The ink of the title of a page, for the light theme and then for the dark theme: the main ink of its category, dark or light enough for text.
TITLE = {
    "speed": ("#123f86", "#a9cbf7"),
    "compare": ("#8a2b10", "#ffb596"),
    "memory": ("#0d4a38", "#9adfc4"),
    "agents": ("#4b2069", "#d9b8f0"),
    "reference": ("#6e4106", "#f3cd8a"),
}

# The band at the top of the index: the category, the composition and the seed of each zone, and the left edge of the part
# of that cover that the zone shows, from 0 to 1.
ZONES = (("speed", 2, "parallel", 0.3), ("compare", 5, "nemochonk-vs-drivers-2026-12", 0.28), ("memory", 2, "flashnext-ngram-q8-results", 0.1),
         ("agents", 3, "index", 0.02), ("reference", 2, "index", 0.3))

# The sign of each category on its button in the index: which of the three accent inks it uses, and 6 rows of 8 cells.
# "#" is the main ink, "o" the accent ink and "." an empty cell.
SIGNS = {
    "speed": (0, ("##..oo..", ".##..oo.", "..##..oo", "..##..oo", ".##..oo.", "##..oo..")),
    "compare": (1, (".###....", "####ooo.", "####oooo", "####oooo", ".###oooo", "....ooo.")),
    "memory": (0, ("########", "#......#", "#..oo..#", "#..oo..#", "#......#", "########")),
    "agents": (0, ("..###o..", ".##..oo.", "##....oo", "##....##", ".##..##.", "..####..")),
    "reference": (2, ("###..ooo", "###..ooo", "........", "........", "###..###", "###..###")),
}

Cell = tuple[float, bool]  # the height from 0 to 1, and whether the cell takes the accent ink
Field = Callable[[float, float], Cell]


def rng(text: str) -> Callable[[], float]:
    """Numbers from 0 to 1 that depend on the text only: a 32-bit hash, as in the approved mockup."""
    mask, state = 0xFFFFFFFF, 2166136261
    for char in text:
        state = ((state ^ ord(char)) * 16777619) & mask

    def step() -> float:
        nonlocal state
        state = ((state ^ state >> 15) * 2246822507) & mask
        state = ((state ^ state >> 13) * 3266489909) & mask
        state ^= state >> 16
        return state / 4294967296
    return step


def bell(distance: float, width: float) -> float:
    return exp(-distance * distance / (2 * width * width))


def part(value: float) -> float:
    return value - floor(value)


def noise(value: float, scale: float) -> float:
    return part(abs(sin(value) * scale))


def lanes(k: list[float]) -> Field:
    def f(x, y):
        n = 8
        row = floor(y * n)
        length = 0.3 + k[row] * 0.68
        if part(y * n) > 0.78 or x >= length:
            return LOW
        return 0.15 + 0.85 * (x / length) ** 2.2, x > length - 0.09
    return f


def chevrons(k):
    n = 3 + floor(k[0] * 2)

    def f(x, y):
        u = (x * ASPECT + abs(y - 0.5) * (0.9 + k[1] * 0.5) + 0.2) * n / ASPECT
        p = part(u)
        return (0.2 + 0.8 * p * 2, floor(u) == 1 + floor(k[2] * n)) if p < 0.5 else LOW
    return f


def slowing_bands(k):
    def f(x, y):
        p = (1 - x) ** 1.7 * (7 + k[0] * 4) + (y - 0.5) * (0.7 if k[1] > 0.5 else -0.7)
        on = part(p) < 0.56
        return 0.2 + 0.8 * x if on else 0.05, on and floor(p) == 1 + floor(k[2] * 2)
    return f


def fan(k):
    ox, oy, n = 0.06, 0.96 if k[0] > 0.5 else 0.04, 9

    def f(x, y):
        a = atan2(abs(y - oy), (x - ox) * ASPECT) / (pi / 2)
        r = hypot((x - ox) * ASPECT, y - oy)
        length = 0.5 + k[floor(a * n) % 10] * 1.35
        return (0.25 + 0.75 * r / length, r > length - 0.17) if x > ox and part(a * n) < 0.66 and 0.12 < r < length else LOW
    return f


def moving_rings(k):
    start = 0.25 + k[0] * 0.12

    def f(x, y):
        for i in range(7):
            r, cx = 0.1 + i * 0.115, start + (6 - i) * 0.075
            if abs(hypot((x - cx) * ASPECT, y - 0.5) - r * 1.25) < 0.03:
                return 1 - i * 0.08, i == 0 or i == 2 + floor(k[1] * 3)
        return LOW
    return f


def two_sets(k):
    o, r = 0.1 + k[0] * 0.05, 0.36 + k[1] * 0.06

    def f(x, y):
        a, b = hypot((x - 0.5 + o) * ASPECT, y - 0.5), hypot((x - 0.5 - o) * ASPECT, y - 0.5)
        if a < r and b < r:
            return 1, True
        return (0.3 + 0.5 * (1 - a / r), False) if a < r else (0.55, True) if b < r else LOW
    return f


def opposed_bands(k):
    def f(x, y):
        n = 7
        m = 0.32 + k[floor(y * n)] * 0.36
        if part(y * n) > 0.74 or abs(x - m) < 0.012:
            return LOW
        return (0.25 + 0.7 * x / m, False) if x < m else (0.25 + 0.7 * (1 - x) / (1 - m), True)
    return f


def two_waves(k):
    def f(x, y):
        a = 0.5 + 0.27 * sin(x * 6.3 + k[0] * 6)
        b = 0.5 + 0.27 * sin(x * 6.3 + k[0] * 6 + 2 + k[1] * 1.6)
        p, q = bell(y - a, 0.06), bell(y - b, 0.06)
        return (max(p, q), q > p) if p > 0.12 or q > 0.12 else LOW
    return f


def two_fabrics(k):
    def f(x, y):
        edge = 0.5 + (y - 0.5) * (0.4 if k[0] > 0.5 else -0.4) + 0.055 * sin(y * 14 + k[1] * 6)
        if x < edge:
            return 0.9 if part(x * 14 + y * 3) < 0.5 else 0.3, False
        return 0.9 if part(y * 7 - x * 3) < 0.5 else 0.3, True
    return f


def offset_halves(k):
    o = 0.1 + k[0] * 0.12

    def f(x, y):
        left = x < 0.5
        r = hypot((x - 0.5) * ASPECT, y - 0.5 + (o if left else -o) / 2) * (8 + floor(k[1] * 3))
        return LOW if abs(x - 0.5) < 0.006 or floor(r) > 5 or part(r) > 0.62 else (1 - floor(r) * 0.12, not left)
    return f


def terrain(k):
    def f(x, y):
        d = y - (0.16 + 0.5 * abs(sin(x * 3.1 + k[0] * 3)) + 0.1 * sin(x * 11 + k[1] * 6))
        return LOW if d < 0 else (min(1, 0.25 + d * 1.5 + 0.18 * sin(d * 42)), d < 0.07)
    return f


def stacked_blocks(k):
    def f(x, y):
        n, m = 16, 7
        i, j = floor(x * n), floor((1 - y) * m)
        top = 1 + floor((0.35 + 0.65 * abs(sin(i * 0.55 + k[0] * 6))) * 5 + k[i % 12] * 1.6)
        return (0.35 + 0.6 * (1 - j / m), j == top - 1) if part(x * n) < 0.84 and part((1 - y) * m) < 0.8 and j < top else LOW
    return f


def nested_frames(k):
    a = 0.5 + (k[0] - 0.5) * 0.3

    def f(x, y):
        d = max(abs(x - a) * 1.25, abs(y - 0.5))
        i = floor(d * 13)
        return (1 - d * 1.1, i == 1 + floor(k[1] * 3) or i == 0) if part(d * 13) < 0.62 else LOW
    return f


def strata(k):
    def f(x, y):
        top = 0
        for i in range(6):
            h = 0.06 + k[i] * 0.17 + 0.035 * sin(x * (4 + i) + k[i + 5] * 6)
            if y < top + h:
                return LOW if y < top + 0.02 else ((0.25, 0.85, 0.45, 1, 0.35, 0.7)[i], i == 1 + floor(k[11] * 4))
            top += h
        return 0.9, False
    return f


def memory_pages(k):
    def f(x, y):
        n = 7
        j = floor(y * n)
        if part(y * n) > 0.78:
            return LOW
        p, i = 0, 0
        while p < 1:
            w = 0.03 + 0.16 * part(sin(j * 31.7 + i * 12.9 + k[0] * 40) * 4375.5)
            if x < p + w:
                if x > p + w - 0.009:
                    return LOW
                q = part(sin(j * 7.3 + i * 3.1 + k[1] * 30) * 999.7)
                return (0.12, False) if q < 0.24 else (0.35 + 0.6 * q, q > 0.84)
            p, i = p + w, i + 1
        return LOW
    return f


def one_path(k):
    def f(x, y):
        v = bell(y - (0.5 + 0.27 * sin(x * 8.4 + k[0] * 6) + 0.08 * sin(x * 21 + k[1] * 6)), 0.07)
        return 0.06 + 0.94 * v, abs(part(x * 6 + k[2]) - 0.5) < 0.07 and v > 0.35
    return f


def subagents(k):
    def f(x, y):
        best, two = 0, False
        for i in range(5):
            t = min(1, max(0, (x - (0.18 + k[i] * 0.14)) / 0.34))
            v = bell(y - (0.5 + (0.08 + i * 0.21 - 0.5) * (t * t * (3 - 2 * t))), 0.026)
            if v > best:
                best, two = v, x > 0.86 - k[i + 5] * 0.16
        return (best, two) if best > 0.12 else LOW
    return f


def loops(k):
    def f(x, y):
        best, two = 0, False
        for i in range(3):
            dx, dy = (x - (0.22 + i * 0.28)) * ASPECT, y - (0.5 + (k[i] - 0.5) * 0.18)
            v = bell(hypot(dx, dy) - (0.23 + k[i + 3] * 0.1), 0.026)
            if v > best:
                best, two = v, part(atan2(dy, dx) / (2 * pi) + k[i + 6]) < 0.2
        return (best, two) if best > 0.12 else LOW
    return f


def four_sessions(k):
    def f(x, y):
        best, which = 0, 0
        for i in range(4):
            v = bell(y - (0.5 + 0.34 * sin(x * 5.2 + i * pi / 2 + k[0] * 6)), 0.034)
            if v > best:
                best, which = v, i
        return (best, which == floor(k[1] * 4)) if best > 0.12 else LOW
    return f


def steps(k):
    points = [(0.08 + i * 0.14, 0.2 + k[i] * 0.6) for i in range(7)]

    def f(x, y):
        for i, (px, py) in enumerate(points):
            if hypot((x - px) * ASPECT, y - py) < 0.07 + k[(i + 4) % 12] * 0.045:
                return 1, i % 3 == floor(k[9] * 3)
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            if ax <= x < bx and abs(y - (ay + (by - ay) * (x - ax) / 0.14)) < 0.03 + abs(by - ay) * 0.03:
                return 0.5, False
        return LOW
    return f


def catalogue(k):
    def f(x, y):
        if part(x * 16) > 0.82 or part(y * 5) > 0.8:
            return LOW
        q = noise(floor(x * 16) * 12.99 + floor(y * 5) * 78.2 + k[0] * 50, 43758.5)
        return (0.14, False) if q < 0.25 else (0.25 + q * 0.75, q > 0.84)
    return f


def discs(k):
    def f(x, y):
        n = 12
        m = n / ASPECT
        q = noise(floor(x * n) * 7.7 + floor(y * m) * 41.3 + k[0] * 50, 9358.5)
        return (0.55 + q * 0.45, q > 0.8) if hypot(part(x * n) - 0.5, part(y * m) - 0.5) < 0.14 + q * 0.32 else LOW
    return f


def shelves(k):
    def f(x, y):
        n = 3
        j, v = floor(y * n), part(y * n)
        if v > 0.9:
            return 0.6, False
        p, i = 0, 0
        while p < 1:
            q = noise(i * 7.9 + j * 51.3 + k[0] * 40, 5341.5)
            w = 0.016 + 0.03 * q
            if x < p + w:
                return LOW if x > p + w - 0.009 or v < 0.1 + 0.32 * part(q * 17) else (0.4 + 0.6 * part(q * 31), part(q * 53) > 0.82)
            p, i = p + w, i + 1
        return LOW
    return f


def tiles(k):
    def f(x, y):
        n, m = 8, 4
        q = noise(floor(x * n) * 5.1 + floor(y * m) * 17.7 + k[0] * 50, 7358.5)
        u, v = part(x * n), part(y * m)
        return (0.45 + 0.5 * part(q * 7), part(q * 13) > 0.74) if (u > v, u < v, u + v > 1, u + v < 1)[floor(q * 4)] else (0.12, False)
    return f


def dial(k):
    cx = 0.5 + (k[0] - 0.5) * 0.36

    def f(x, y):
        r = hypot((x - cx) * ASPECT, y - 0.5) * 7.4
        i = floor(r)
        a = part(atan2(y - 0.5, (x - cx) * ASPECT) / (2 * pi) + k[i % 12])
        return (0.4 + 0.6 * k[(i + 6) % 12], a < 0.1) if part(r) < 0.68 and a < 0.3 + k[(i + 3) % 12] * 0.65 else LOW
    return f


FIELDS = {
    "speed": (lanes, chevrons, slowing_bands, fan, moving_rings),
    "compare": (two_sets, opposed_bands, two_waves, two_fabrics, offset_halves),
    "memory": (terrain, stacked_blocks, nested_frames, strata, memory_pages),
    "agents": (one_path, subagents, loops, four_sessions, steps),
    "reference": (catalogue, discs, shelves, tiles, dial),
}


def numbers(category: str, seed: str) -> list[float]:
    random = rng(category + seed)
    return [random() for _ in range(12)]


def size(height: float) -> int:
    """The height of a cell in hundredths of a row, from 9 to 88."""
    return floor(max(1.6, min(1, height) * CELL_H * 0.88) / CELL_H * 100 + 0.5)


def cells(category: str, composition: int, seed: str) -> list[list[tuple[int, bool]]]:
    """34 rows of 128 cells: the height in hundredths of a row, from 9 to 88, and whether the cell takes the accent ink."""
    field = FIELDS[category][composition - 1](numbers(category, seed))
    out = []
    for j in range(ROWS):
        row = [field((i + 0.5) / COLUMNS, (j + 0.5) / ROWS) for i in range(COLUMNS)]
        out.append([(size(height), bool(two)) for height, two in row])
    return out


def marks(grid: list[list[tuple[int, bool]]], accent: bool) -> str:
    """The path of the cells of one ink: vertical strokes with relative moves, column by column, in units of UNIT px.

    The scale is the same in both directions. With two scales, the browser draws a thin stroke too pale in a small image.
    """
    step, row_h = round(CELL_W / UNIT), CELL_H / UNIT
    path, x, y = [f"M{step // 2} 0"], 0, 0
    for i in range(len(grid[0])):
        for j in range(ROWS):
            height, two = grid[j][i]
            if two != accent or (height == EMPTY and not two):  # the dashed lines draw the empty cells
                continue
            length = round(height * row_h / 100)
            top = round((j + 0.5) * row_h - length / 2)
            dy = top - y
            path.append(f"m{(i - x) * step}{'' if dy < 0 else ' '}{dy}v{length}")
            x, y = i, top + length
    return "".join(path)


def inks(category: str, composition: int, seed: str) -> tuple[tuple[str, str, str], tuple[str, str, str]]:
    """The ground, the main ink and the accent ink of a cover, for the light theme and for the dark theme."""
    which = (composition - 1 + floor(numbers(category, seed)[10] * 3)) % 3
    light, dark = ((ground, ink, accents[which]) for ground, ink, accents in INK[category])
    return light, dark


def strokes(lines: str, grid: list[list[tuple[int, bool]]], ink: str, accent: str) -> str:
    """The cells of a grid: the dashed lines of the empty cells, then the marks of the two inks."""
    return (f'<path d="{lines}" stroke-width="1.6" stroke-dasharray="{CELL_W * 0.62:.6g} {CELL_W * 0.38:.6g}" style="stroke:{ink}"/>'
            f'<g transform="scale({UNIT})" stroke-width="31"><path d="{marks(grid, False)}" style="stroke:{ink}"/>'
            f'<path d="{marks(grid, True)}" style="stroke:{accent}"/></g>')


def svg(category: str, composition: int, seed: str, mode: str) -> str:
    """The drawing. mode: "inline" follows the color-scheme of the page, "file" the theme of the system, "light" is fixed."""
    grid = cells(category, composition, seed)
    light, dark = inks(category, composition, seed)
    if mode == "inline":
        colours, style = [f"light-dark({a},{b})" for a, b in zip(light, dark)], ""
    elif mode == "file":
        colours = [f"var(--{n})" for n in "abc"]
        style = ("<style>svg{" + ";".join(f"--{n}:{c}" for n, c in zip("abc", light)) + "}@media(prefers-color-scheme:dark){svg{"
                 + ";".join(f"--{n}:{c}" for n, c in zip("abc", dark)) + "}}</style>")
    elif mode == "light":
        colours, style = list(light), ""
    else:
        raise ValueError(f"unknown mode {mode!r}")
    ground, ink, accent = colours
    start = CELL_W * 0.19
    lines = "".join(f"M{start:.5g} {(j + 0.5) * CELL_H:.5g}H{W}" for j in range(ROWS))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" preserveAspectRatio="xMidYMid slice">{style}'
            f'<path d="M0 0H{W}V{H}H0z" style="fill:{ground}"/><g fill="none">'
            f'{strokes(lines, grid, ink, accent)}</g></svg>')


def zone_edge(zone: int, row: int, columns: int, slant: int) -> int:
    """The first column of a zone of the band in this row. The edge between two zones moves by `slant` columns from top to bottom."""
    if zone in (0, len(ZONES)):
        return columns * zone // len(ZONES)
    return round(zone * columns / len(ZONES) + slant * ((ROWS - 1) / 2 - row) / ROWS)


def band(columns: int, slant: int) -> str:
    """The drawing at the top of the index: one grid with a zone for each category. It follows the color-scheme of the page."""
    width, parts = columns * CELL_W, []
    for i, (category, composition, seed, left) in enumerate(ZONES):
        field = FIELDS[category][composition - 1](numbers(category, seed))
        ground, ink, accent = (f"light-dark({a},{b})" for a, b in zip(*inks(category, composition, seed)))
        starts = [zone_edge(i, j, columns, slant) for j in range(ROWS)]
        grid = [[(EMPTY, False)] * columns for _ in range(ROWS)]
        for j, start in enumerate(starts):
            for x in range(start, zone_edge(i + 1, j, columns, slant)):
                height, two = field(left + (x + 0.5 - i * columns / len(ZONES)) / COLUMNS, (j + 0.5) / ROWS)
                grid[j][x] = size(height), bool(two)
        # The ground goes to the right edge, and the next zone covers the rest of it: no line shows between two grounds.
        edge = "".join(f"H{start * CELL_W:.6g}V{(j + 1) * CELL_H:.6g}" for j, start in enumerate(starts))
        lines = "".join(f"M{(start + 0.19) * CELL_W:.6g} {(j + 0.5) * CELL_H:.5g}H{zone_edge(i + 1, j, columns, slant) * CELL_W:.6g}"
                        for j, start in enumerate(starts))
        parts.append(f'<path d="M{width:.6g} 0{edge}H{width:.6g}z" style="fill:{ground}"/><g fill="none">{strokes(lines, grid, ink, accent)}</g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.6g} {H}" preserveAspectRatio="xMidYMid slice">'
            f'{"".join(parts)}</svg>')


def sign(category: str) -> str:
    """The icon of a category, 27 px wide: the cells of a cover on a grid of whole pixels, so that they stay sharp in a small size."""
    which, rows = SIGNS[category]
    light, dark = ((ground, ink, accents[which]) for ground, ink, accents in INK[category])
    ground, ink, accent = (f"light-dark({a},{b})" for a, b in zip(light, dark))
    paths = {"#": "", "o": "", ".": ""}
    for j, row in enumerate(rows):
        for i, cell in enumerate(row):
            paths[cell] += f"M{i * 3 + 3} {j * 4 + 3}v1" if cell == "." else f"M{i * 3 + 3} {j * 4 + 2}v3"
    return (f'<svg viewBox="0 0 27 27" width="27" height="27" aria-hidden="true"><path d="M0 0H27V27H0z" style="fill:{ground}"/>'
            f'<g fill="none" stroke-width="2"><path d="{paths["."]}" style="stroke:{ink}" opacity=".45"/><path d="{paths["#"]}" style="stroke:{ink}"/>'
            f'<path d="{paths["o"]}" style="stroke:{accent}"/></g></svg>')
