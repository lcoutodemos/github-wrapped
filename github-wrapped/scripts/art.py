"""Raster lettering, tile alphabet and counter drums for portrait motion graphics."""

import os
from functools import lru_cache
from math import ceil, cos, floor, pi, sin

from PIL import Image, ImageDraw, ImageFont


@lru_cache(32)
def font(size, bold):
    candidates = [
        os.environ.get("WRAPPED_BOLD" if bold else "WRAPPED_REGULAR"),
        "Arial Bold.ttf" if bold else "Arial.ttf",
        "arialbd.ttf" if bold else "arial.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
        "LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf",
    ]
    for name in candidates:
        if not name:
            continue
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    raise ValueError("Set WRAPPED_REGULAR and WRAPPED_BOLD to installed TrueType font files")


W, H = 1080, 1350
INK = "#071c18"
KEY = "#98fd6c"
WARM = "#fff7e7"
GREEN = ["#d6e6ca", "#a2ed76", "#46c65a", "#0b904a", "#024a36"]


def mix(a, b, p):
    return a + (b - a) * p


def sat(p):
    return max(0, min(1, p))


def ease(p):
    p = sat(p)
    return p * p * p * (10 + p * (6 * p - 15))


def at(x, a, b):
    return ease((x - a) / (b - a))


@lru_cache(150)
def rgb(c):
    return tuple(bytes.fromhex(c[1:])) if isinstance(c, str) else c


def tint(a, b, p):
    return tuple(round(mix(x, y, sat(p))) for x, y in zip(rgb(a), rgb(b)))


def plane(c):
    return Image.new("RGB", (W, H), c)


@lru_cache(180)
def typeink(s, h, weight=1, gap=-0.051):
    f = font(round(h * 2 / 0.72), weight == 1)
    m = Image.new("L", (ceil(f.getlength(s)) + 3 * h, h * 5))
    x = h / 2
    d = ImageDraw.Draw(m)
    for c in s:
        d.text((round(x), h * 3), c, fill=255, anchor="ls", font=f)
        x += f.getlength(c) + gap * f.size
    return m.crop(m.getbbox())


@lru_cache(140)
def textmask(s, h, width, weight, gap):
    m = typeink(s, h, weight, gap)
    z = min(0.5, width / m.width)
    return m.resize(
        (max(1, round(m.width * z)), max(1, round(m.height * z))), Image.Resampling.LANCZOS
    )


def stamp(im, mask, x, y, c, a=1, align=0):
    if a <= 0:
        return
    x = round(x - mask.width * (1 + align) / 2)
    y = round(y - mask.height / 2)
    im.paste(
        c, (x, y, x + mask.width, y + mask.height), mask if a >= 1 else mask.point(lambda u: u * a)
    )


def text(im, s, x, y, h, c=INK, a=1, width=950, weight=1, gap=None, align=0, dy=0):
    if a <= 0:
        return
    m = textmask(
        str(s), h, width, weight, gap if gap is not None else (-0.044 if h < 95 else -0.052)
    )
    stamp(im, m, x, y + (1 - a) * dy, c, a, align)


@lru_cache(400)
def corner(w, r):
    k = 3 if w < 200 else 2
    m = Image.new("L", (k * w, k * w))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, k * w - 1, k * w - 1), r * k, 255)
    return m.resize((w, w), Image.Resampling.LANCZOS)


def tile(im, x, y, w, c, r=0.19):
    w = round(w)
    if w < 1 or x + w / 2 <= 0 or y + w / 2 <= 0 or x - w / 2 >= W or y - w / 2 >= H:
        return
    x, y = round(x - w / 2), round(y - w / 2)
    im.paste(c, (x, y, x + w, y + w), corner(w, round(w * r)))


# Each tuple gives ink runs in one row, including both ends.
GLYPHS = {
    "1": ["35", "25", "15", "35", "35", "35", "35", "35", "17", "17"],
    "3": ["07", "08", "68", "68", "27", "28", "68", "68", "08", "07"],
    "4": ["57", "47", "37", "24 67", "13 67", "02 67", "08", "08", "67", "67"],
    "5": ["08", "08", "02", "02", "07", "08", "68", "68", "08", "07"],
    "8": ["17", "08", "02 68", "02 68", "17", "17", "02 68", "02 68", "08", "17"],
    "9": ["17", "08", "01 68", "01 68", "08", "18", "68", "01 68", "08", "17"],
    "2": ["17", "08", "02 68", "68", "47", "26", "14", "02", "08", "08"],
    "0": ["17", "08", "01 78", "01 78", "01 78", "01 78", "01 78", "01 78", "08", "17"],
    "6": ["17", "08", "02 78", "02", "08", "08", "02 78", "01 78", "08", "17"],
    "7": ["08", "08", "68", "57", "46", "35", "24", "13", "13", "13"],
}


def points(year):
    out = []
    for j, n in enumerate(year):
        for r, line in enumerate(GLYPHS[n]):
            for a, b in line.split():
                for x in range(int(a), int(b) + 1):
                    out.append((x + (j % 2) * 10, r + (j // 2) * 11))
    return out


def make_matte(m, x, y):
    mask = Image.new("L", (W, H))
    mask.paste(m, (x - m.width // 2, y - m.height // 2))
    return mask


def symbol(kind, s):
    size = s * 3
    layer = Image.new("L", (size, size))
    d = ImageDraw.Draw(layer)
    if kind == "star":
        pts = []
        for i in range(10):
            r = size * (0.512 if i % 2 == 0 else 0.252)
            a = (i - 2.5) * pi / 5
            pts.append((0.5 * size + r * cos(a), 0.535 * size + r * sin(a)))
        d.polygon(pts, 255)
    else:

        def dot(x, y):
            x *= size
            y *= size
            r = size * 0.15
            d.ellipse((x - r, y - r, x + r, y + r), 255)
            r = size * 0.059
            d.ellipse((x - r, y - r, x + r, y + r), 0)

        def line(points):
            d.line(
                [(int(size * x), int(size * y)) for x, y in points],
                255,
                round(size * 0.102),
                joint="curve",
            )

        line(
            [
                (0.20, 0.16),
                (0.20, 0.325),
                (0.22, 0.39),
                (0.265, 0.424),
                (0.735, 0.424),
                (0.78, 0.39),
                (0.80, 0.325),
                (0.8, 0.16),
            ]
        )
        line([(0.50, 0.425), (0.50, 0.83)])
        for x, y in [(0.2, 0.16), (0.8, 0.16), (0.5, 0.84)]:
            dot(x, y)
    return layer.resize((s, s), Image.Resampling.LANCZOS)


symbol = lru_cache(60)(symbol)


@lru_cache(240)
def drum(ch, height, width):
    return textmask(ch, height, width, 1, 0)


def counter(im, amount, x, y, h, color, alpha, width, n, dy):
    # Each column has its own brake. Keep the baseline, comma and advance
    # stationary as shorter and longer forms roll through.
    if alpha <= 0:
        return
    s = f"{amount:,}"
    pitch = min(h * 0.79, width / (len(s) - 0.55 * s.count(",")))
    ul = round(x - (len(s) - 0.55 * s.count(",")) * pitch / 2)
    height = round(pitch / 0.79)
    mid = round(y + (1 - alpha) * dy - (height * 0.068 if "," in s else 0))
    for j, d in enumerate(s):
        if d == ",":
            stamp(
                im,
                drum(",", height, int(pitch * 0.37)),
                ul + pitch * 0.22,
                mid + height * 0.497,
                color,
                alpha,
            )
            ul += pitch * 0.45
            continue
        progress = at(n, 0, 0.969 - 0.054 * (len(s) - 1 - j))
        d0 = (int(d) + 10 - (j + 2)) % 10
        pos = (j + 2) * progress
        distance = round(1.16 * height)
        strip = Image.new("L", (round(pitch), distance))
        for t in (floor(pos), floor(pos) + 1):
            m = drum(str((t + d0) % 10), height, round(pitch * 0.93))
            strip.paste(
                m,
                (
                    (strip.width - m.width) // 2,
                    round((distance - m.height) / 2 + distance * (t - pos)),
                ),
            )
        stamp(im, strip, ul + pitch / 2, mid, color, alpha)
        ul += pitch
