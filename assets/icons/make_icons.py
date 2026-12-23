"""Generate raw outline icons (512x512, black stroke, no fill) in the style of the bot's star."""
import math
import re
import pathlib
import sys

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
SW = 36  # stroke width, ~7% of the canvas like the reference star


def pt(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.cos(a), cy - r * math.sin(a)


def f(x, y):
    return f"{x:.1f} {y:.1f}"


def gear():
    cx = cy = 256
    teeth, ro, ri = 8, 205, 160
    pts = []
    for i in range(teeth):
        base = i * 360 / teeth
        for d, r in ((-13, ri), (-8, ro), (8, ro), (13, ri)):
            pts.append(pt(cx, cy, r, base + d))
    # inner arcs between teeth are approximated by the polygon: shortcut: polygon, fine at emoji size
    d = "M" + " L".join(f(*p) for p in pts) + " Z"
    return f'<path d="{d}"/><circle cx="256" cy="256" r="62"/>'


def wheel():
    lines = "".join(
        f'<path d="M{f(*pt(256, 256, 72, a))} L{f(*pt(256, 256, 196, a))}"/>' for a in range(30, 360, 60)
    )
    return f'<circle cx="256" cy="256" r="196"/><circle cx="256" cy="256" r="72"/>{lines}'


def sun():
    rays = "".join(
        f'<path d="M{f(*pt(256, 256, 150, a))} L{f(*pt(256, 256, 214, a))}"/>' for a in range(0, 360, 45)
    )
    return f'<circle cx="256" cy="256" r="92"/>{rays}'


def moon():
    # crescent: outer circle minus a circle shifted up-right
    c1, r1 = (240, 270), 190
    c2, r2 = (345, 180), 160
    dx, dy = c2[0] - c1[0], c2[1] - c1[1]
    d = math.hypot(dx, dy)
    a = (r1**2 - r2**2 + d**2) / (2 * d)
    h = math.sqrt(r1**2 - a**2)
    mx, my = c1[0] + a * dx / d, c1[1] + a * dy / d
    p1 = (mx + h * dy / d, my - h * dx / d)
    p2 = (mx - h * dy / d, my + h * dx / d)
    return f'<path d="M{f(*p1)} A{r1} {r1} 0 1 0 {f(*p2)} A{r2} {r2} 0 0 1 {f(*p1)} Z"/>'


def history():
    cx, cy, r = 266, 256, 178
    start, end = pt(cx, cy, r, 165), pt(cx, cy, r, 205)
    # arrowhead at the open end (start), pointing along the counterclockwise direction
    # tip a bit past the arc end, along the counterclockwise tangent (screen coords)
    t = math.radians(165)
    dx, dy = -math.sin(t), -math.cos(t)
    tx, ty = start[0] + 30 * dx, start[1] + 30 * dy
    arms = []
    for turn in (40, -40):
        a = math.atan2(-dy, -dx) + math.radians(turn)
        arms.append((tx + 80 * math.cos(a), ty + 80 * math.sin(a)))
    head = f'<path d="M{f(*arms[0])} L{f(tx, ty)} L{f(*arms[1])}"/><path d="M{f(*start)} L{f(tx, ty)}"/>'
    arc = f'<path d="M{f(*start)} A{r} {r} 0 1 1 {f(*end)}"/>'
    return arc + head + '<path d="M266 150 V256 L336 306"/>'


ICONS = {
    # priority 1: result and preview
    "share": (
        # one closed outline (box + cone + handle): tiny enclosed gaps get flooded by the sticker effect
        '<path d="M40 200 H132 L330 110 V400 L232 355 L246 424 H184 L168 320 L132 305 H40 Z"/>'
        '<path d="M132 200 V305"/>'
        '<path d="M392 195 Q422 255 392 315"/>'
        '<path d="M446 150 Q492 255 446 360"/>'
    ),
    "gradient": (
        '<path d="M46 366 A210 210 0 0 1 466 366 H326 A70 70 0 0 0 186 366 Z"/>'
        '<path d="M116 366 A140 140 0 0 1 396 366"/>'
    ),
    "lighter": sun(),
    "darker": moon(),
    "fav": (
        '<path d="M256 432 C120 342 58 262 58 190 C58 120 113 78 170 78 C210 78 240 103 256 135 '
        'C272 103 302 78 342 78 C399 78 454 120 454 190 C454 262 392 342 256 432 Z"/>'
    ),
    "palette": (
        '<path d="M256 58 C380 58 460 140 460 238 C460 318 400 342 350 332 C308 324 288 352 304 386 '
        'C322 426 290 454 240 454 C130 454 52 372 52 256 C52 144 140 58 256 58 Z"/>'
        # paint dots are solid: a hollow 30 px circle would close up after the outline effect
        '<g fill="#000"><circle cx="168" cy="196" r="28"/><circle cx="256" cy="142" r="28"/>'
        '<circle cx="348" cy="176" r="28"/><circle cx="150" cy="310" r="28"/></g>'
    ),
    "back": (
        # one closed band (U-turn with an arrowhead) so the sticker fill can color it like the old icon
        '<path d="M200 145 H320 A155 155 0 0 1 320 455 H110 V365 H320 A65 65 0 0 0 320 235 H200 V290 L60 190 L200 90 Z"/>'
    ),
    "bubble": (
        '<path d="M196 330 C196 288 128 250 128 178 C128 108 186 54 256 54 C326 54 384 108 384 178 '
        'C384 250 316 288 316 330 Z"/>'
        '<path d="M196 390 H316"/><path d="M218 450 H294"/>'
    ),
    # priority 2: /help menu
    "holo": (
        '<path d="M210 100 Q228 262 390 282 Q228 302 210 462 Q192 302 30 282 Q192 262 210 100 Z"/>'
        '<path d="M390 44 Q398 112 466 120 Q398 128 390 196 Q382 128 314 120 Q382 112 390 44 Z"/>'
    ),
    "trash": (
        '<path d="M76 132 H436"/><path d="M200 132 V70 H312 V132"/>'
        '<path d="M114 132 L146 446 H366 L398 132"/>'
        '<path d="M214 204 V374"/><path d="M298 204 V374"/>'
    ),
    "avatar": (
        '<circle cx="256" cy="256" r="196"/><circle cx="256" cy="200" r="72"/>'
        '<path d="M113 390 C150 300 362 300 399 390"/>'
    ),
    "wheel": wheel(),
    "book": (
        '<path d="M256 130 C200 94 130 88 58 104 V410 C130 394 200 400 256 436 Z"/>'
        '<path d="M256 130 C312 94 382 88 454 104 V410 C382 394 312 400 256 436 Z"/>'
    ),
    "search": '<circle cx="214" cy="214" r="136"/><path d="M314 314 L440 440" stroke-width="56"/>',
    "pipette": (
        '<g transform="rotate(45 256 256)">'
        '<rect x="206" y="30" width="100" height="110" rx="46"/>'
        '<rect x="160" y="140" width="192" height="76" rx="22"/>'
        '<path d="M216 216 V370 L256 450 L296 370 V216"/></g>'
    ),
    "history": history(),
    "gear": gear(),
    "layers": (
        '<path d="M256 78 L452 178 L256 278 L60 178 Z"/>'
        '<path d="M60 264 L256 364 L452 264"/><path d="M60 348 L256 448 L452 348"/>'
    ),
    "tag": (
        '<path d="M70 110 C70 88 88 70 110 70 H242 L452 280 L280 452 L70 242 Z"/>'
        '<circle cx="164" cy="164" r="34" fill="#000"/>'
    ),
}

def star(cx=256, cy=270, ro=218, ri=96):
    pts = [pt(cx, cy, ro if i % 2 == 0 else ri, 90 + i * 36) for i in range(10)]
    return '<path d="M' + " L".join(f(*p) for p in pts) + ' Z"/>'


def band(points, half):
    """Closed outline of a thick polyline (miter joins), so a check mark can take the fill."""
    def offset(a, b, side):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        ox, oy = -dy / n * half * side, dx / n * half * side
        return (a[0] + ox, a[1] + oy), (b[0] + ox, b[1] + oy)

    def meet(l1, l2):
        (x1, y1), (x2, y2) = l1
        (x3, y3), (x4, y4) = l2
        d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / d
        return x1 + t * (x2 - x1), y1 + t * (y2 - y1)

    sides = []
    for side in (1, -1):
        segs = [offset(points[i], points[i + 1], side) for i in range(len(points) - 1)]
        line = [segs[0][0]] + [meet(segs[i], segs[i + 1]) for i in range(len(segs) - 1)] + [segs[-1][1]]
        sides.append(line)
    outline = sides[0] + sides[1][::-1]
    return '<path d="M' + " L".join(f(*p) for p in outline) + ' Z"/>'


CHECK = [(96, 270), (208, 382), (420, 150)]

ICONS.update({
    "star": star(),
    "check": band(CHECK, 48),
    "ok": (
        '<circle cx="256" cy="256" r="204"/>'
        '<path d="M150 262 L224 336 L364 186"/>'
    ),
    "warn": (
        '<path d="M256 40 L486 446 H26 Z"/>'
        # solid black glyph (data-solid: left out of the sticker's white pass)
        '<path data-solid="1" fill="#000" d="M244 196 H268 L262 280 H250 Z"/>'
        '<circle data-solid="1" fill="#000" cx="256" cy="364" r="12"/>'
    ),
    "support": (
        '<path d="M256 48 L440 112 V236 C440 350 362 428 256 466 C150 428 72 350 72 236 V112 Z"/>'
    ),
    # docs (GitBook): a closed book with its page block, not GitBook's logo
    "docs": (
        '<path d="M100 112 C100 80 122 58 152 58 H414 V390 H152 C122 390 100 410 100 434 Z"/>'
        '<path d="M100 434 C100 460 122 474 152 474 H414 V390"/>'
        '<path d="M196 150 H340"/><path d="M196 216 H300"/>'
    ),
})

HEAD = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">'
    f'<g fill="none" stroke="#000" stroke-width="{SW}" stroke-linecap="round" stroke-linejoin="round">'
)
for name, body in ICONS.items():
    (OUT / f"{name}.svg").write_text(f"{HEAD}{body}</g></svg>\n")

# sticker variant: every line becomes black-white-black as vector strokes, interiors stay transparent for the fill.
# Drawn here because a raster "outside stroke" effect leaves wavy, stepped edges.
OUTER, CORE = 48, 24  # total line width and its white core, in 512-canvas units
STICKER = OUT.parent / "svg-sticker"
STICKER.mkdir(exist_ok=True)
for name, body in ICONS.items():
    body = body.replace(' stroke-width="56"', "")
    layers = "".join(
        f'<g fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</g>'
        for color, width, body in (("#000", OUTER, body), ("#fff", CORE, re.sub(r"<[^>]*data-solid[^>]*/>", "", body)))
    )
    (STICKER / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">{layers}</svg>\n'
    )

# contact sheet for a visual check
cols = 5
cells = []
for i, (name, body) in enumerate(ICONS.items()):
    x, y = (i % cols) * 560, (i // cols) * 620
    cells.append(
        f'<g transform="translate({x + 24} {y + 24})"><rect width="512" height="512" fill="#ddd"/>'
        f'<g fill="none" stroke="#000" stroke-width="{SW}" stroke-linecap="round" stroke-linejoin="round">{body}</g>'
        f'<text x="256" y="570" font-size="44" text-anchor="middle" font-family="sans-serif">{name}</text></g>'
    )
rows = math.ceil(len(ICONS) / cols)
(OUT.parent / "sheet.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{cols * 560}" height="{cols * 560}" '
    f'viewBox="0 0 {cols * 560} {cols * 560}"><rect width="100%" height="100%" fill="#fff"/>{"".join(cells)}</svg>\n'
)
print(len(ICONS), "icons")
