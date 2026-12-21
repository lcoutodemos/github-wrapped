"""The edit is timed in seconds. Each frame can be rendered independently."""

import calendar
import warnings
from functools import lru_cache
from math import exp, pi, sin

import numpy as np
from art import (
    GREEN,
    INK,
    KEY,
    WARM,
    H,
    W,
    at,
    corner,
    counter,
    make_matte,
    mix,
    plane,
    points,
    stamp,
    symbol,
    text,
    textmask,
    tile,
    tint,
)
from PIL import Image, ImageDraw, ImageFilter
from stats import require

BG = "#090b0c"
MINT = "#95fb88"
WHITE = "#faf8ef"
GOLD = "#ffdf43"
MONTH = calendar.month_name


def label(d):
    return f"{calendar.month_abbr[d.month]} {d.day}"


def slots(days):
    first = days[0]
    start = (first.weekday() + 1) % 7
    return {d: divmod(start + (d - first).days, 7) for d in days}


def hourly(h):
    return str(h % 12 or 12) + (" am" if h < 12 else " pm")


@lru_cache(24)
def frame_mask(w, h, r):
    mask = Image.new("L", (2 * w, 2 * h))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 2 * r, 255)
    return mask.resize((w, h), Image.Resampling.LANCZOS)


def inset(im, src, x, y, w, h, r):
    im.paste(src, (round(x - w / 2), round(y - h / 2)), frame_mask(w, h, r))


@lru_cache(80)
def glint(k):
    t = k / 1000
    y, x = np.mgrid[-48:48, -48:48]
    d = x - 0.48 * y + 0.0018 * y * y - (t - 0.5) * 210
    v = 0.22 * np.exp(-0.5 * (d / 9) ** 2) + 0.115 * np.exp(-0.5 * ((d + 12) / 23) ** 2)
    return Image.fromarray((255 * v * min(1, t * 5, (1 - t) * 5)).astype("uint8"))


class Film:
    def __init__(self, data, frames=None):
        self.cards = {}
        self.s = data
        require(
            data.total > 0,
            "No active dates. Ask for another interval or an approved project story.",
        )
        self.frames = frames
        self.letters = sorted(points(f"{data.year:04}"))
        self.grid = slots(data.dates)
        self.step = min(28, 976 / (1 + max(x for x, y in self.grid.values())))
        self.best = data.ranked[0]
        self.mgrid = slots(data.months[self.best])
        self.focus = max(self.mgrid, key=data.count.get)
        self.spacing = min(94, 490 / (1 + max(x for x, y in self.mgrid.values())))
        self.anchor = self.monthpos(self.focus)
        self.hourly = bool(data.hours and sum(data.hours))
        self.bars = data.hours if self.hourly else data.weekdays
        self.high = self.bars.index(max(self.bars))
        self.n = len(data.table)
        self.category = (
            "public project"
            if data.projects
            else ("active month" if self.n == 1 else "busiest month")
        ) + ("" if self.n == 1 else "s")
        self.montage = data.clips or [p["clip"] for p in data.projects if "clip" in p]
        if len(self.montage) > 18:
            extra = len(self.montage) - 18
            warnings.warn(
                f"The montage uses the first 18 recordings. It leaves {extra} unused. Reorder clips to change the selection.",
                stacklevel=2,
            )
            self.montage = self.montage[:18]
        self.rowtime = 2.8 if self.n > 1 else 3.65
        self.end = 29.3 + self.n * self.rowtime
        self.duration = round(self.end + 5.9, 2)
        self.samples = (
            [1.2, 5.7, 9, 12.7, 18.6, 24.5, 28.6]
            + [29.3 + self.rowtime * (j + 0.55) for j in range(self.n)]
            + [self.end + 1.98, self.duration - 0.5]
        )
        self.labels = (
            ["Year", "Calendar", "Peak", "Activity", "Pattern", "Montage", "Chapter"]
            + [r[0] for r in data.table]
            + ["Totals", "Next year"]
        )
        for name, *_ in data.table:
            require(
                len(name) <= 32 and textmask(name, 42, 387, 10, -0.025).height >= 24,
                "Shorten the on-screen project label with the owner",
            )

    def monthpos(self, d):
        i, j = self.mgrid[d]
        return (
            298 + self.spacing * (i - max(x for x, y in self.mgrid.values()) / 2),
            900 + self.spacing * (j - 3),
        )

    def calendar(self, t):
        s = self.s
        a = at(t, 2.86, 4.40)
        b = at(t, 6.65, 7.59)
        im = plane(tint(KEY, WARM, a))
        text(im, "My year on GitHub", 540, 103, 57, INK, 1 - at(t, 2.68, 3.5), dy=-88)
        text(
            im,
            label(s.dates[0]) + " – " + label(s.dates[-1]),
            540,
            1266,
            41,
            INK,
            1 - at(t, 2.68, 3.5),
            weight=10,
            dy=90,
        )
        # The numerals are a stencil. Extra cells enter or retire during the fold.
        width = max(x for x, y in self.grid.values())
        targets = sorted(s.active, key=lambda d: self.grid[d])
        if a < 1:
            for j, (u, v) in enumerate(self.letters):
                x, y = 126 + 46 * u, 215 + 46 * v
                p = at(a, 0.08 * u / 18, 0.92 + 0.08 * u / 18)
                wave = max(
                    exp(-(((t * 60 - f - u * 1.1 - v * 0.35) / 9) ** 2))
                    for f in (0, 43, 85, 112, 140)
                )
                col = tint(
                    INK,
                    "#0da457",
                    max(
                        exp(-(((u + 0.56 * v - (t * 60 - f) * 0.34) / 3.65) ** 2))
                        for f in (-27, 40, 108)
                    ),
                )
                if j < len(targets):
                    d = targets[j]
                    i, k = self.grid[d]
                    tx = 540 + self.step * (i - width / 2)
                    ty = 675 + self.step * (k - 3)
                    x = mix(x, tx, at(p, 0.27, 0.96))
                    y = mix(y, ty, at(p, 0, 0.85)) + sin(pi * p) ** 3 * 78 * sin(u * 0.35 - 3 * p)
                    size = mix(41 - 7 * wave, self.step * 0.79, p)
                    col = tint(col, GREEN[s.level[d]], p)
                else:
                    y = mix(y, 675, p)
                    size = (41 - 7 * wave) * (1 - at(p, 0.28, 0.98))
                tile(im, x, y + wave * 5, size, col)
        mapped = set(targets[: len(self.letters)])
        for d, (i, k) in self.grid.items():
            if a < 1 and d in mapped:
                continue
            x = 540 + self.step * (i - width / 2)
            y = 675 + self.step * (k - 3)
            size = self.step * 0.79 * at(a, 0.44, 1)
            if d.month == self.best:
                tx, ty = self.monthpos(d)
                x, y = mix(x, tx, b), mix(y, ty, b)
                size = mix(size, self.spacing * 0.87, b)
            else:
                size *= 1 - at(b, 0, 0.35)
            tile(im, x, y, size, GREEN[s.level[d]])
            if d == self.focus and 8.03 < t < 9.27:
                w = round(size)
                light = glint(round(1000 * at(t, 8.03, 9.27))).resize((w, w))
                mask = Image.composite(light, Image.new("L", (w, w)), corner(w, round(w * 0.19)))
                im.paste(
                    "#e4ffea",
                    (
                        round(x - w / 2),
                        round(y - w / 2),
                        round(x - w / 2) + w,
                        round(y - w / 2) + w,
                    ),
                    mask,
                )
        vis = at(t, 3.88, 4.43) * (1 - at(t, 6.41, 7.0))
        roll = at(t, 3.73, 5.05)
        counter(im, len(s.active), 540, 286, 310, INK, vis, 918, roll, -85)
        text(
            im,
            "active day" if len(s.active) == 1 else "active days",
            540,
            520,
            55,
            INK,
            vis,
            weight=10,
            dy=-52,
        )
        counter(im, s.total, 540, 958, 258, INK, vis, 934, roll, 88)
        text(
            im,
            "contribution" if s.total == 1 else "contributions",
            540,
            1204,
            54,
            INK,
            vis,
            weight=10,
            dy=60,
        )
        p = at(t, 6.95, 7.65)
        text(im, "Busiest month", 540, 155, 49, INK, p, weight=10, dy=-65)
        text(im, MONTH[self.best], 540, 302, 143, INK, p, 945, dy=-85)
        n = s.volume(self.best)
        text(
            im,
            f"{n:,} contribution" + ("s" if n != 1 else ""),
            540,
            455,
            48,
            INK,
            p,
            weight=10,
            dy=-50,
        )
        p = at(t, 7.35, 7.94)
        text(
            im,
            "Busiest day" if self.focus == s.peak else "Peak this month",
            805,
            650,
            42,
            INK,
            p,
            420,
            10,
            dy=60,
        )
        text(im, label(self.focus), 805, 755, 80, INK, p, 430, dy=75)
        n = s.count[self.focus]
        counter(im, n, 805, 937, 167, INK, p, 420, at(t, 7.72, 8.42), 88)
        text(im, "contribution" + ("s" if n != 1 else ""), 805, 1089, 39, INK, p, 425, 10, dy=66)
        return im

    def chart(self, t):
        s = self.s
        im = plane(BG)
        intro = at(t, 10.93, 11.6) * (1 - at(t, 14.18, 14.82))
        peak = at(t, 14.77, 15.55)
        legend = at(t, 16, 16.75)
        h = self.high
        if self.hourly:
            top, caption = sum(self.bars), "local commits"
            title = hourly(h) + " to " + hourly((h + 1) % 24)
            groups = [(list(range(9, 18)), "9 am – 6 pm"), ([22, 23, 0, 1, 2, 3], "10 pm – 4 am")]
            order = list(range(6, 24)) + list(range(6))
            step = 38
        else:
            top, caption = s.streak, "day streak"
            title = calendar.day_name[h]
            groups = [(list(range(5)), "Weekdays"), ([5, 6], "Weekends")]
            order = list(range(7))
            step = 130
        low, what = (
            (s.pulls, "pull requests opened")
            if s.pulls is not None
            else (s.count[s.peak], "most contributions in a day")
        )
        if top == 1 and self.hourly:
            caption = "local commit"
        if s.pulls == 1:
            what = "pull request opened"
        text(im, f"{top:,}", 540, 226, 199, WHITE, intro, 883, dy=-60)
        text(im, caption, 540, 423, 49, MINT, intro, weight=10, dy=-45)
        text(im, f"{low:,}", 540, 972, 195, WHITE, intro, 800, dy=64)
        text(im, what, 540, 1160, 49, MINT, intro, weight=10, dy=49)
        text(
            im,
            "Busiest hour" if self.hourly else "Peak day of the week",
            540,
            135,
            45,
            WHITE,
            peak,
            weight=10,
            dy=-40,
        )
        peak_color = MINT if h in groups[0][0] else GOLD if h in groups[1][0] else WHITE
        text(im, title, 540, 278, 84, tint(GOLD, peak_color, legend), peak, 925, dy=-60)
        unit = "commit" if self.hourly else "contribution"
        text(
            im,
            f"{max(self.bars):,} " + unit + ("s" if max(self.bars) != 1 else ""),
            540,
            416,
            48,
            WHITE,
            peak,
            weight=10,
            dy=-32,
        )
        for i, k in enumerate(order):
            x = 540 + step * (i - (len(order) - 1) / 2)
            u = at(at(t, 10.78, 11.83), 0.32 * i / len(order), 0.68 + 0.32 * i / len(order))
            height = round(max(2, 185 * self.bars[k] / max(self.bars)) * u) if self.bars[k] else 0
            col = MINT if k in groups[0][0] else GOLD if k in groups[1][0] else "#4b5454"
            base = tint("#328950", GOLD, peak) if k == h else "#328950"
            col = tint(base, peak_color if k == h else col, legend)
            w = round(0.74 * step)
            if height:
                ImageDraw.Draw(im).rounded_rectangle(
                    (x - w / 2, 710 - height, x + w / 2 - 1, 709), min(6, height // 2), fill=col
                )
            if not self.hourly or k % 6 == 0:
                text(
                    im,
                    hourly(k) if self.hourly else calendar.day_abbr[k],
                    x,
                    767,
                    29,
                    WHITE,
                    u,
                    154,
                    10,
                    dy=17,
                )
            if k == h:
                self.contact = (x, 617.5, w, col)
        for j, (ids, lbl) in enumerate(groups):
            x = 301 + 478 * j
            text(
                im,
                f"{sum(self.bars[i] for i in ids) / sum(self.bars):.1%}",
                x,
                988,
                103,
                [MINT, GOLD][j],
                legend,
                421,
                dy=48,
            )
            text(im, lbl, x, 1127, 40, WHITE, legend, 435, 10, dy=42)
        return im

    def card(self, index, wide):
        key = index, wide
        if key not in self.cards:
            self.cards[key] = self._card(index, wide)
        return self.cards[key]

    def _card(self, index, wide):
        s = self.s
        m = s.ranked[index % len(s.ranked)]
        size = (864, 540) if wide else (530, 530)
        bg = [WARM, KEY, "#153d30", GOLD][index % 4]
        ink = WHITE if bg == "#153d30" else INK
        im = Image.new("RGB", size, bg)
        cx = size[0] // 2
        if wide and s.projects:
            # A graphic title plate for a repository without a recording.
            name = s.table[index][0]
            glyph = name[0].upper()
            mask = textmask(glyph, 326, 510, 1, -0.03).resize((17, 14), Image.Resampling.BOX)
            for y in range(14):
                for x in range(17):
                    if mask.getpixel((x, y)) > 108:
                        tile(im, cx + (x - 8) * 25, 223 + (y - 6.5) * 25, 21, ink)
            text(im, name, cx, 460, 45, ink, width=750)
        else:
            if not wide and (index >= len(s.ranked) or index > 4):
                d = max(s.months[m], key=s.count.get)
                text(im, label(d), cx, 92, 49, ink, width=450)
                text(im, f"{s.count[d]:,}", cx, 254, 182, ink, width=470)
                text(
                    im,
                    "contribution" + ("s" if s.count[d] != 1 else ""),
                    cx,
                    420,
                    39,
                    ink,
                    width=457,
                    weight=10,
                )
                return im
            if wide:
                m = s.ranked[index]
            im = Image.new("RGB", size, WARM)
            ink = INK
            text(im, MONTH[m], cx, 79, 49, ink, width=470)
            region = slots(s.months[m])
            right = max(x for x, y in region.values())
            for d, (x, y) in region.items():
                color = GREEN[s.level[d]]
                tile(im, cx + 44 * (x - right / 2), 269 + 44 * (y - 3), 37, color)
            n = s.volume(m)
            text(
                im,
                f"{n:,} contribution" + ("s" if n != 1 else ""),
                cx,
                463,
                30,
                ink,
                width=457,
                weight=10,
            )
        return im

    def montage_frame(self, i, t, front):
        index = i - 1 if front else i + 3
        if 0 <= index < len(self.montage) and (not front or i <= 3):
            return self.frames(self.montage[index], max(0, t - 21.33), False)
        return self.card(i if front else i + 3, False)

    def fly(self, t):
        a = at(t, 21.33, 22.80)
        if a < 1:
            im = self.chart(t)
            im = Image.blend(im, plane(BG), at(a, 0.01, 0.35))
        else:
            im = plane(BG)
        track = max(0, min(1, (t - 21.75) / 6.08))
        camera = 1135 * (0.45 * track + 0.55 * at(track, 0, 1))
        if a > 0:
            for layer, (w0, depth) in enumerate([(168, 0.26), (226, 0.48), (531, 1)]):
                u = at(a, [0.43, 0.31, 0.23][layer], 1)
                sides = [0] if layer == 2 else [-1, 1]
                for side in sides:
                    for j in range(6 if side else 5):
                        i = j if not side else (j * 2 + (side == 1) + layer * 3)
                        x = 540 + side * ((410 if layer else 390) + sin(i * 4.8) * 33)
                        y = [80, 145, 33][layer] + j * [325, 328, 573][layer] + side * 98
                        y = 675 + (y - 675 - camera * depth) * (1 + 0.56 * (1 - u))
                        x = 540 + (x - 540) * (1 + 0.69 * (1 - u))
                        w = h = round((w0 + sin(i * 2.34) * 12) * u * (0.52 + 0.48 * u))
                        opening = side == 0 and j == 1 and a < 1
                        if opening:
                            bx, by, bw, c = self.contact
                            x, y = mix(bx, 540, a), mix(by, 606 - camera, a)
                            w, h = round(mix(bw, 540, a)), round(mix(185, 540, a))
                        if w < 3 or y - h / 2 >= H or y + h / 2 <= 0:
                            continue
                        src = self.montage_frame(i, t, not side)
                        src = src.resize((h, h), Image.Resampling.BILINEAR)
                        if layer == 0:
                            src = Image.blend(
                                Image.new("RGB", src.size, BG),
                                src.filter(ImageFilter.GaussianBlur(2)),
                                0.68,
                            )
                        if opening:
                            left = (h - w) // 2
                            src = src.crop((left, 0, left + w, h))
                            src = Image.blend(Image.new("RGB", src.size, c), src, at(a, 0.06, 0.48))
                        inset(im, src, x, y, w, h, round(min(w, h) * 0.083))
        return im

    def chapter(self, t):
        z = at(t, 26.8, 27.78)
        im = self.fly(t) if z < 0.83 else plane(INK)
        if not z:
            return im
        m = textmask(str(self.n), 810, 864, 1, -0.03)
        scale = 1 + 3 * (1 - z)
        if z < 1:
            m = m.resize(
                (round(m.width * scale), round(m.height * scale)), Image.Resampling.BILINEAR
            )
        out = plane(KEY)
        out.paste(
            Image.blend(im, plane(INK), at(z, 0.23, 0.83)),
            (0, 0),
            make_matte(m, 540, round(mix(675, 580, z))),
        )
        if z < 0.17:
            out = Image.blend(im, out, at(z, 0, 0.17))
        text(out, self.category, 540, 1146, 78, INK, at(t, 27.45, 27.87), 905, dy=85)
        return out

    def board(self, t):
        s = self.s
        im = plane(BG)
        j = min(self.n - 1, max(0, int((t - 29.3) / self.rowtime)))
        local = max(0, t - 29.3 - j * self.rowtime)
        text(im, f"{self.n} " + self.category, 108, 135, 55, WHITE, width=860, align=-1)
        clip = s.projects[j].get("clip") if s.projects else None
        if clip:
            src = self.frames(clip, local, True)
        else:
            src = self.card(j, True)
            k = 1 + 0.033 * at(local, 0, self.rowtime)
            src = src.resize((round(864 * k), round(540 * k)), Image.Resampling.BILINEAR)
            x, y = (src.width - 864) // 2, (src.height - 540) // 2
            src = src.crop((x, y, x + 864, y + 540))
        inset(im, src, 540, 495, 864, 540, 44)
        heads = ["Stars", "Forks"] if s.projects else ["Contributions", "Active days"]
        for name, x in zip(heads, [715, 972]):
            text(im, name, x, 847, 30, "#b7bab8", width=211, weight=10, align=1)
        for i, (name, stars, forks) in enumerate(s.table):
            c = MINT if i == j else WHITE
            y = 932 + i * 90
            text(im, name, 108, y, 42, c, width=387, weight=10, align=-1, gap=-0.025)
            for value, x in [(stars, 715), (forks, 972)]:
                text(im, f"{value:,}", x, y, 41, c, width=210, weight=10, align=1, gap=-0.027)
        return im

    def closing(self, t):
        s = self.s
        im = plane(WARM)
        stars = sum(p["stars"] for p in s.projects)
        forks = sum(p["forks"] for p in s.projects)
        if s.projects and (stars or forks):
            title = "Thank you for"
            pairs = [
                (stars, "star" if stars == 1 else "stars"),
                (forks, "fork" if forks == 1 else "forks"),
            ]
        else:
            title = "My year in numbers"
            pairs = [
                (s.streak, "day streak"),
                (len(s.ranked), "active month" + ("s" if len(s.ranked) != 1 else "")),
            ]
        text(im, title, 540, 169, 69, INK, width=914, weight=10)
        for i, (num, name) in enumerate(pairs):
            y = 485 + 490 * i
            if stars or forks:
                stamp(im, symbol(["star", "fork"][i], 189), 172, y, INK)
            x = 665 if stars or forks else 540
            counter(im, num, x, y, 202, INK, 1, 660, at(t, self.end + 0.42, self.end + 1.42), 0)
            text(im, name, x, y + 213, 66, INK, weight=10)
        rise = at(t, self.end + 2.72, self.end + 4.13)
        if rise:
            y0 = round(H * (1 - rise))
            im.paste(KEY, (0, y0, W, H))
            text(im, "See you in", 540, 113 + y0, 65, INK)
            for x, y in points(f"{s.year + 1:04}"):
                delay = (20 - y) * 0.022 + x * 0.008
                fade = at(at(t, self.end + 4.13, self.end + 5.52), delay, 0.39 + delay)
                tile(im, 126 + x * 46, 245 + y * 46 + y0, 41, tint("#0d9948", INK, fade))
        return im

    def paint(self, t):
        if t < 10.37:
            return self.calendar(t)
        if t < 11.43:
            a = at(t, 10.37, 11.43)
            im = self.calendar(t)
            x, y = mix(self.anchor[0], 540, a), mix(self.anchor[1], 675, a)
            w, h = (
                round(mix(self.spacing * 0.87, 1336, a)),
                round(mix(self.spacing * 0.87, 1650, a)),
            )
            left, top = round(x - w / 2), round(y - h / 2)
            new = Image.blend(plane(GREEN[self.s.level[self.focus]]), self.chart(t), at(a, 0, 0.35))
            inset(im, new.crop((left, top, left + w, top + h)), x, y, w, h, round(mix(14, 88, a)))
            return im
        if t < 21.33:
            return self.chart(t)
        if t < 29.05:
            return self.chapter(t)
        if t < 30.15:
            im = self.chapter(t)
            dy = round(H * at(t, 29.05, 30.15))
            im.paste(im.crop((0, dy, W, H)), (0, 0))
            im.paste(self.board(t), (0, H - dy))
            return im
        if t < self.end:
            return self.board(t)
        im = self.closing(t)
        if t < self.end + 0.92:
            dy = round(H * at(t, self.end, self.end + 0.92))
            im.paste(self.board(t), (0, -dy))
            im.paste(self.closing(t), (0, H - dy))
        return im
