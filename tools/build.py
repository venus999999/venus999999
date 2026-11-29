"""Build every SVG the README shows, in a dark and a light version.

    assets/card_{theme}.<hash>.svg        neofetch-style card with the ASCII avatar
    assets/link_{name}_{theme}.<hash>.svg the three buttons under the card
    assets/pacman_{theme}.<hash>.svg      contribution graph eaten by Pac-Man

Each file name carries a hash of its content and README.md is rewritten to
point at it. raw.githubusercontent.com keeps serving an old copy of a file
for a while after a push (and ignores ?v= tricks), so a changed image has to
get a new name to show up at once.

Reads cache/data.json (tools/fetch_data.py) and assets/avatar_ascii.json
(tools/make_ascii.py). Standard library only, so the Action needs no installs.
"""

import datetime as dt
import hashlib
import json
import re
from xml.sax.saxutils import escape

from profile import (ASCII, ASSETS, CLAUDE_CORAL, DATA, LINKS, LOGIN, ROOT,
                     STATS, SYSTEM, THEMES)

README = ROOT / "README.md"

FONT = "Consolas,'DejaVu Sans Mono','Liberation Mono',Menlo,monospace"
WIDTH = 1018  # card, buttons and board share it, so they stack as one block


def num(n):
    return "—" if n is None else f"{n:,}".replace(",", " ")


def svg(width, height, body, extra_style=""):
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="{FONT}">\n'
        f"<style>text,tspan{{white-space:pre}}.px{{shape-rendering:crispEdges}}{extra_style}</style>\n"
        f"{body}\n</svg>\n"
    )


def pixels(rows, unit, ox=0.0, oy=0.0, mark="#"):
    """One <path> d for every `mark` in a list of strings, merged per run."""
    d = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            if row[x] != mark:
                x += 1
                continue
            start = x
            while x < len(row) and row[x] == mark:
                x += 1
            w = (x - start) * unit
            d.append(f"M{ox + start * unit:g} {oy + y * unit:g}h{w:g}v{unit:g}h{-w:g}z")
    return "".join(d)


# --- Card --------------------------------------------------------------------

LINE_CHARS = 56   # widest line; fits 16px in any monospace font
VALUE_COL = 22    # where values start
HALF = 27         # each stats column


def key_line(key, value):
    lead = f". {key}:"
    dots = max(2, VALUE_COL - len(lead) - 2)
    return [("dots", ". "), ("key", key), ("fg", ":"), ("dots", " " + "." * dots + " "),
            ("value", value)]


def rule_line(title, cls="title"):
    return [("fg", "─ "), (cls, title), ("fg", " " + "─" * (LINE_CHARS - len(title) - 3))]


def stat_half(label, value, lead):
    text = f"{lead}{label}: "
    dots = HALF - len(text) - len(value) - 1
    parts = [("dots", lead)] if lead else []
    return parts + [("key", label), ("fg", ":"), ("dots", " " + "." * dots + " "),
                    ("value", value)]


def card_lines(data):
    s = data["stats"]
    values = {
        "total": num(s["total"]),
        "private": num(s["private"]),
        "year": num(s["year"]),
        "streak": f"{s['streak']} jours",
        "active_days": num(s["active_days"]),
        "followers": num(s["followers"]),
    }
    head = f"{LOGIN}@github"
    lines = [[("title", head), ("fg", " " + "─" * (LINE_CHARS - len(head) - 1))]]
    for item in SYSTEM:
        if item is None:
            lines.append([])
        elif item[0] == "section":
            lines.append(rule_line(item[1]))
        else:
            lines.append(key_line(item[0], item[1].format(since=data["since"])))
    for (l1, k1), (l2, k2) in STATS:
        left = stat_half(l1, values[k1], ". ")
        right = stat_half(l2, values[k2], "")
        lines.append(left + [("fg", "  ")] + right)
    lines.append([])
    lines.append("prompt")
    return lines


def build_card(theme, data, art):
    t = THEMES[theme]
    lines = card_lines(data)
    x, top, step = 452, 36, 20
    height = top + (len(lines) - 1) * step + 26

    out = [f'<rect width="{WIDTH}" height="{height}" rx="15" fill="{t["bg"]}"/>']

    # ASCII avatar: one <text> per row, each stretched to the exact width so
    # the art keeps its shape whatever monospace font the viewer has.
    size = 412
    cols, rows = art["cols"], art["rows"]
    ax, ay = 22, (height - size) / 2
    rh = size / rows
    out.append(f'<g fill="{t["art"]}" font-size="{rh * 1.22:.2f}" xml:space="preserve">')
    for i, row in enumerate(art[theme]):
        if not row.strip():
            continue
        lead = len(row) - len(row.lstrip())
        body = row.strip()
        cw = size / cols
        out.append(
            f'<text x="{ax + lead * cw:.2f}" y="{ay + (i + 0.85) * rh:.2f}" '
            f'textLength="{len(body) * cw:.2f}" lengthAdjust="spacingAndGlyphs">{escape(body)}</text>'
        )
    out.append("</g>")

    colours = {"title": t["key"], "key": t["key"], "value": t["value"], "dots": t["dots"], "fg": t["fg"]}
    out.append(f'<g font-size="16" fill="{t["fg"]}" xml:space="preserve">')
    for i, line in enumerate(lines):
        y = top + i * step
        if line == "prompt":
            out.append(
                f'<text x="{x}" y="{y}"><tspan fill="{t["key"]}">&gt; </tspan>'
                f'<tspan fill="{t["value"]}">█<animate attributeName="opacity" values="1;0" '
                f'dur="1.06s" calcMode="discrete" repeatCount="indefinite"/></tspan></text>'
            )
            continue
        if not line:
            continue
        spans = []
        for cls, text in line:
            weight = ' font-weight="bold"' if cls == "title" else ""
            spans.append(f'<tspan fill="{colours[cls]}"{weight}>{escape(text)}</tspan>')
        out.append(f'<text x="{x}" y="{y}">{"".join(spans)}</text>')
    out.append("</g>")
    return svg(WIDTH, height, "\n".join(out))


# --- Buttons -----------------------------------------------------------------

ICONS = {
    "terminal": [
        "############",
        "#..........#",
        "############",
        "#..........#",
        "#.#........#",
        "#..#.......#",
        "#.#..####..#",
        "#..........#",
        "############",
    ],
    "folder": [
        "#####.......",
        "#...#######.",
        "#.........#.",
        "############",
        "#..........#",
        "#..........#",
        "#..........#",
        "#..........#",
        "############",
    ],
}
# Octicons mark-github (MIT), 16x16.
GITHUB_MARK = (
    "M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 "
    "0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 "
    "0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 "
    "1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61"
    ".55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 "
    "0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"
)


def build_button(theme, label, icon, accent):
    t = THEMES[theme]
    w, h, p = round(WIDTH / 3, 3), 60, 3
    inner = t["page"] if theme == "dark" else "#ffffff"
    # Pixel-stepped frame: the corners are cut one unit in.
    frame = f"M{p * 2} 0h{w - p * 4}v{p}h{p}v{h - p * 2}h{-p}v{p}h{-(w - p * 4)}v{-p}h{-p}v{-(h - p * 2)}h{p}z"
    fill = (f"M{p * 3} {p}h{w - p * 6}v{p}h{p}v{h - p * 4}h{-p}v{p}h{-(w - p * 6)}v{-p}h{-p}"
            f"v{-(h - p * 4)}h{p}z")
    text_w = len(label) * 10.6
    icon_w, gap = 24, 12
    left = (w - (icon_w + gap + text_w)) / 2
    if icon == "github":
        glyph = f'<path transform="translate({left:.2f},18) scale(1.5)" fill="{accent}" d="{GITHUB_MARK}"/>'
    else:
        glyph = f'<path class="px" fill="{accent}" d="{pixels(ICONS[icon], 2, left, 21)}"/>'
    body = (
        f'<path class="px" d="{frame}" fill="{t["border"]}"/>'
        f'<path class="px" d="{fill}" fill="{inner if theme == "light" else t["bg"]}"/>'
        f'<rect class="px" x="{p * 3}" y="{h - p * 2}" width="{w - p * 6}" height="{p}" fill="{accent}"/>'
        f"{glyph}"
        f'<text x="{left + icon_w + gap:.2f}" y="36" font-size="18" fill="{t["fg"]}" '
        f'textLength="{text_w:.1f}" lengthAdjust="spacingAndGlyphs">{escape(label)}</text>'
    )
    return svg(w, h, body)


# --- Pac-Man board -----------------------------------------------------------

U = 2            # one sprite pixel
CELL = 14
PITCH = 18
STEP = 0.07      # seconds to cross one day
INTRO = 1.4      # full board, Pac-Man waiting
OUTRO = 2.6      # empty board, final score, then the loop restarts
LEVEL_MIX = (0.10, 0.32, 0.52, 0.74, 1.0)
# Chasers: (days behind Pac-Man, trait, seconds per stride). Different
# strides on purpose, so the three never march in lock-step.
CAST = ((5, "blink", 0.34), (8, "wave", 0.30), (11, "hop", 0.38))
MONTHS = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", "Juil", "Aoû", "Sep", "Oct", "Nov", "Déc"]
DAYS = {1: "Lun", 3: "Mer", 5: "Ven"}

PAC = {
    "open": ["..#####..", ".#######.", "#######..", "######...", "#####....",
             "######...", "#######..", ".#######.", "..#####.."],
    "half": ["..#####..", ".#######.", "#########", "#######..", "#####....",
             "#######..", "#########", ".#######.", "..#####.."],
    "shut": ["..#####..", ".#######.", "#########", "#########", "#########",
             "#########", "#########", ".#######.", "..#####.."],
}
CLAUDE = {
    "body": ["..########..", "..########..", "..########..", "..########..", "..########.."],
    "eyes": ["............", "....#..#....", "....#..#...."],
    "shut": ["............", "............", "....#..#...."],
    "arms": ["............", "............", "............", "##........##"],
    "up":   ["............", "#..........#", "##........##"],
    "legs_a": [".", ".", ".", ".", ".", "..#.#..#.#..", "..#.#..#.#.."],
    "legs_b": [".", ".", ".", ".", ".", "..#.#..#.#..", "..#....#...."],
}


def mix(a, b, f):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(pa, pb))


def kt(x):
    return f"{x:.5f}".rstrip("0").rstrip(".") if x else "0"


def window(t_on, t_off, total):
    """Discrete opacity that is 1 between t_on and t_off, 0 elsewhere."""
    if t_on <= 0:
        return f'values="1;0" keyTimes="0;{kt(t_off / total)}"'
    if t_off >= total:
        return f'values="0;1" keyTimes="0;{kt(t_on / total)}"'
    return f'values="0;1;0" keyTimes="0;{kt(t_on / total)};{kt(t_off / total)}"'


def flip(period, frames, index):
    """Discrete opacity showing frame `index` of `frames` equal slices of period."""
    vals = ";".join("1" if i == index else "0" for i in range(frames))
    keys = ";".join(kt(i / frames) for i in range(frames))
    return (f'<animate attributeName="opacity" values="{vals}" keyTimes="{keys}" '
            f'dur="{period}s" calcMode="discrete" repeatCount="indefinite"/>')


def build_pacman(theme, data):
    t = THEMES[theme]
    weeks = data["calendar"]["weeks"]
    n_weeks = len(weeks)
    grid_w = (n_weeks - 1) * PITCH + CELL
    label_w = 36
    gx = (WIDTH - grid_w - label_w) / 2 + label_w
    gy = 74
    height = gy + 6 * PITCH + CELL + 46

    # Boustrophedon: down the first week, up the next, and so on.
    order = []
    for j in range(n_weeks):
        rows = range(7) if j % 2 == 0 else range(6, -1, -1)
        order.extend((j, r) for r in rows)
    n = len(order)
    t0 = INTRO
    t_pac = t0 + (n - 1) * STEP
    last_lag = max(c[0] for c in CAST)
    total = round(t0 + (n - 1 + last_lag) * STEP + OUTRO, 3)
    T = f'dur="{total}s" repeatCount="indefinite"'

    def centre(j, r):
        return gx + j * PITCH + CELL / 2, gy + r * PITCH + CELL / 2

    # Path through every slot centre; every slot is one PITCH apart, so linear
    # motion along it is one day per STEP.
    pts = []
    for j in range(n_weeks):
        top, bottom = centre(j, 0), centre(j, 6)
        pts.extend([top, bottom] if j % 2 == 0 else [bottom, top])
    path = "M" + "L".join(f"{x:g},{y:g}" for x, y in pts)

    colours = [mix(t["bg"], t["fg"], f) for f in LEVEL_MIX]
    out = [f'<rect width="{WIDTH}" height="{height:g}" rx="15" fill="{t["bg"]}"/>']

    # Labels
    out.append(f'<g font-size="12" fill="{t["dots"]}">')
    # A month is labelled on the week it starts; a label with no room before
    # the next one (the partial first week, usually) is dropped.
    starts, previous = [], None
    for j, week in enumerate(weeks):
        first = next((d for d in week if d), None)
        if first and int(first["date"][5:7]) != previous:
            previous = int(first["date"][5:7])
            starts.append((j, previous))
    for k, (j, month) in enumerate(starts):
        room = (starts[k + 1][0] if k + 1 < len(starts) else n_weeks) - j
        if room >= 3:
            out.append(f'<text x="{gx + j * PITCH:g}" y="{gy - 10}">{MONTHS[month - 1]}</text>')
    for r, name in DAYS.items():
        out.append(f'<text x="{gx - 8:g}" y="{gy + r * PITCH + CELL - 3}" text-anchor="end">{name}</text>')
    legend_y = gy + 6 * PITCH + CELL + 28
    lx = gx + grid_w - 5 * PITCH - 40
    out.append(f'<text x="{lx - 8:g}" y="{legend_y}" text-anchor="end">Moins</text>')
    out.append(f'<text x="{lx + 5 * PITCH:g}" y="{legend_y}">Plus</text>')
    out.append(f'<text x="{gx:g}" y="{legend_y}">Pac-Man mange mes contributions, trois Claude le poursuivent</text>')
    out.append("</g>")
    for i, c in enumerate(colours):
        out.append(f'<rect x="{lx + i * PITCH:g}" y="{legend_y - 11}" width="{CELL}" height="{CELL}" rx="3" fill="{c}"/>')

    # Days, each switching to the empty colour as the mouth reaches it.
    eat_at = {}
    for i, (j, r) in enumerate(order):
        eat_at[(j, r)] = max(0.0, t0 + (i - 0.35) * STEP)
    out.append("<g>")
    for j, week in enumerate(weeks):
        for r, day in enumerate(week):
            if not day:
                continue
            x, y = gx + j * PITCH, gy + r * PITCH
            fill = colours[day["level"]]
            if day["level"] == 0:
                out.append(f'<rect x="{x:g}" y="{y:g}" width="{CELL}" height="{CELL}" rx="3" fill="{fill}"/>')
                continue
            out.append(
                f'<rect x="{x:g}" y="{y:g}" width="{CELL}" height="{CELL}" rx="3" fill="{fill}">'
                f'<animate attributeName="fill" values="{fill};{colours[0]}" '
                f'keyTimes="0;{kt(eat_at[(j, r)] / total)}" calcMode="discrete" {T}/></rect>'
            )
    out.append("</g>")

    # Header: the year's total, and an arcade score that counts what is eaten.
    year = data["calendar"]["total"]
    out.append(f'<text x="{gx:g}" y="34" font-size="15" fill="{t["fg"]}">'
               f'<tspan fill="{t["key"]}" font-weight="bold">{num(year)}</tspan> contributions sur les 12 derniers mois</text>')
    events = [(0.0, 0)]
    score = 0
    for i, (j, r) in enumerate(order):
        day = weeks[j][r] if r < len(weeks[j]) else None
        if day and day["count"]:
            score += day["count"]
            events.append((eat_at[(j, r)], score))
    sx = gx + grid_w
    out.append(f'<g font-size="15" text-anchor="end" fill="{t["key"]}" font-weight="bold">')
    for k, (start, value) in enumerate(events):
        end = events[k + 1][0] if k + 1 < len(events) else total
        if end - start <= 0:
            continue
        out.append(
            f'<text x="{sx:g}" y="34" opacity="{1 if start == 0 else 0}">SCORE {value:06d}'
            f'<animate attributeName="opacity" {window(start, end, total)} calcMode="discrete" {T}/></text>'
        )
    out.append("</g>")

    # Game over, over the empty board.
    t_end = t0 + (n - 1 + last_lag) * STEP + 0.3
    out.append(
        f'<text x="{gx + grid_w / 2:g}" y="{gy + 3 * PITCH + CELL / 2 + 8:g}" font-size="26" '
        f'font-weight="bold" text-anchor="middle" letter-spacing="6" fill="{t["key"]}" opacity="0">'
        f'GAME OVER<animate attributeName="opacity" {window(t_end, total, total)} calcMode="discrete" {T}/></text>'
    )

    # Claudes first, so Pac-Man is drawn on top if they ever meet.
    for lag, trait, stride in CAST:
        start, end = t0 + lag * STEP, t0 + (n - 1 + lag) * STEP
        ox, oy = -6 * U, -4 * U
        parts = [f'<path class="px" fill="{CLAUDE_CORAL}" d="{pixels(CLAUDE["body"], U, ox, oy)}"/>']
        eyes = f'<path class="px" fill="#1b1f24" d="{pixels(CLAUDE["eyes"], U, ox, oy)}"/>'
        if trait == "blink":
            shut = f'<path class="px" fill="#1b1f24" d="{pixels(CLAUDE["shut"], U, ox, oy)}"/>'
            blink = 'keyTimes="0;0.9;0.96" dur="2.4s" calcMode="discrete" repeatCount="indefinite"'
            eyes = (f'<g>{eyes}<animate attributeName="opacity" values="1;0;1" {blink}/></g>'
                    f'<g opacity="0">{shut}<animate attributeName="opacity" values="0;1;0" {blink}/></g>')
        parts.append(eyes)
        arms = f'<path class="px" fill="{CLAUDE_CORAL}" d="{pixels(CLAUDE["arms"], U, ox, oy)}"/>'
        if trait == "wave":
            up = f'<path class="px" fill="{CLAUDE_CORAL}" d="{pixels(CLAUDE["up"], U, ox, oy)}"/>'
            arms = f'<g>{arms}{flip(0.28, 2, 0)}</g><g opacity="0">{up}{flip(0.28, 2, 1)}</g>'
        parts.append(arms)
        for k, frame in enumerate(("legs_a", "legs_b")):
            hidden = ' opacity="0"' if k else ""
            parts.append(f'<g{hidden}><path class="px" fill="{CLAUDE_CORAL}" '
                         f'd="{pixels(CLAUDE[frame], U, ox, oy)}"/>{flip(stride, 2, k)}</g>')
        sprite = "".join(parts)
        if trait == "hop":
            sprite = (f'<g>{sprite}<animateTransform attributeName="transform" type="translate" '
                      f'values="0 0;0 -2;0 -4;0 -2" dur="{stride}s" calcMode="discrete" '
                      f'repeatCount="indefinite"/></g>')
        out.append(
            f'<g opacity="0"><animate attributeName="opacity" {window(start, end + 0.2, total)} '
            f'calcMode="discrete" {T}/>'
            f'<animateMotion path="{path}" keyPoints="0;0;1;1" '
            f'keyTimes="0;{kt(start / total)};{kt(end / total)};1" calcMode="linear" {T}/>'
            f"{sprite}</g>"
        )

    # Pac-Man, chomping, turned to face the way he moves.
    frames = []
    for k, name in enumerate(("open", "half", "shut", "half")):
        hidden = ' opacity="0"' if k else ""
        frames.append(f'<g{hidden}><path class="px" fill="{t["key"]}" '
                      f'd="{pixels(PAC[name], U, -4.5 * U, -4.5 * U)}"/>{flip(0.24, 4, k)}</g>')
    out.append(
        f'<g><animate attributeName="opacity" {window(0, t_pac + 0.2, total)} calcMode="discrete" {T}/>'
        f'<animateMotion path="{path}" keyPoints="0;0;1;1" '
        f'keyTimes="0;{kt(t0 / total)};{kt(t_pac / total)};1" calcMode="linear" rotate="auto" {T}/>'
        f'{"".join(frames)}</g>'
    )
    return svg(WIDTH, round(height), "\n".join(out))


def publish(name, body, readme):
    """Write assets/<name>.<hash>.svg, drop older copies, point the README at it."""
    file = f"{name}.{hashlib.sha1(body.encode()).hexdigest()[:8]}.svg"
    for old in [ASSETS / f"{name}.svg", *ASSETS.glob(f"{name}.*.svg")]:
        if old.name != file:
            old.unlink(missing_ok=True)
    (ASSETS / file).write_text(body, encoding="utf-8")
    return re.sub(rf"assets/{name}(\.[0-9a-f]{{8}})?\.svg", f"assets/{file}", readme)


def main():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    art = json.loads(ASCII.read_text(encoding="utf-8"))
    ASSETS.mkdir(exist_ok=True)
    readme = README.read_text(encoding="utf-8")
    for theme in THEMES:
        readme = publish(f"card_{theme}", build_card(theme, data, art), readme)
        readme = publish(f"pacman_{theme}", build_pacman(theme, data), readme)
        for i, (label, _url, icon) in enumerate(LINKS):
            accent = THEMES[theme]["key"] if i % 2 == 0 else THEMES[theme]["value"]
            readme = publish(f"link_{label.lower()}_{theme}",
                             build_button(theme, label, icon, accent), readme)
    README.write_text(readme, encoding="utf-8", newline="\n")
    print(f"built {len(THEMES)} themes, updated {data['updated']}")


if __name__ == "__main__":
    main()
