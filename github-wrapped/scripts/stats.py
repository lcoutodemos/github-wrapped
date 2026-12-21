"""Small interchange format shared by live collection and offline films."""

import calendar
import math
from collections import defaultdict
from datetime import date, timedelta


def require(ok, message):
    if not ok:
        raise ValueError(message)


def whole(x):
    return type(x) is int and x >= 0


def dates(start, stop):
    a, b = date.fromisoformat(start), date.fromisoformat(stop)
    require(a <= b and a.year == b.year and b.year < 9999, "Choose a range in one calendar year")
    return [a + timedelta(days=i) for i in range((b - a).days + 1)]


def media(item):
    require(
        isinstance(item, dict) and isinstance(item.get("path"), str) and item["path"],
        "Each media item needs a path",
    )
    for key, limit in [("start", 1e7), ("x", 1), ("y", 1)]:
        v = item.get(key, 0)
        require(
            type(v) in (int, float) and math.isfinite(v) and 0 <= v <= limit, f"Invalid media {key}"
        )


class Year:
    def __init__(self, doc):
        self.doc = doc
        self.dates = dates(doc["from"], doc["to"])
        self.year = self.dates[0].year
        rows = doc["days"]
        require(
            [r[0] for r in rows] == [d.isoformat() for d in self.dates],
            "Days must cover the entire range exactly once in date order",
        )
        self.count = {}
        self.level = {}
        self.months = defaultdict(list)
        self.streak = run = 0
        self.weekdays = [0] * 7
        for d, (_, n, level) in zip(self.dates, rows):
            require(
                whole(n) and whole(level) and level <= 4 and bool(n) == bool(level),
                f"Invalid activity on {d}",
            )
            self.count[d], self.level[d] = n, level
            self.weekdays[d.weekday()] += n
            self.months[d.month].append(d)
            run = run + 1 if n else 0
            self.streak = max(run, self.streak)
        self.total = sum(self.count.values())
        if "contributions" in doc:
            require(doc["contributions"] == self.total, "Daily sum differs from contribution total")
        self.active = [d for d in self.dates if self.count[d]]
        self.peak = max(self.dates, key=self.count.get)
        self.ranked = sorted(
            (m for m in self.months if self.volume(m)), key=lambda m: -self.volume(m)
        )
        self.hours = doc.get("hours")
        if self.hours is not None:
            require(
                len(self.hours) == 24 and all(map(whole, self.hours)),
                "Use 24 nonnegative hourly counts",
            )
        self.pulls = doc.get("pulls")
        require(self.pulls is None or whole(self.pulls), "Invalid opened pull requests")
        projects = doc.get("projects", [])
        require(isinstance(projects, list), "Use a list for projects")
        names = set()
        for p in projects:
            name = p["name"]
            require(
                isinstance(name, str)
                and name.isprintable()
                and name.strip()
                and name.casefold() not in names,
                "Provide distinct, legible project names",
            )
            names.add(name.casefold())
            require(whole(p["stars"]) and whole(p["forks"]), "Invalid repository counts")
            if "clip" in p:
                media(p["clip"])
        self.projects = projects[:4]
        self.clips = doc.get("clips", [])
        require(isinstance(self.clips, list), "Use a list for clips")
        for clip in self.clips:
            media(clip)
        if "music" in doc:
            media(doc["music"])
        self.table = [(p["name"], p["stars"], p["forks"]) for p in self.projects]
        if not self.table:
            self.table = [
                (
                    calendar.month_name[m],
                    self.volume(m),
                    sum(self.count[d] > 0 for d in self.months[m]),
                )
                for m in self.ranked[:4]
            ]

    def volume(self, m):
        return sum(self.count[d] for d in self.months[m])

    def summary(self):
        return {
            "start": self.doc["from"],
            "end": self.doc["to"],
            "contributions": self.total,
            "active": len(self.active),
            "streak": self.streak,
            "month": calendar.month_name[self.ranked[0]] if self.ranked else None,
            "day": self.peak.isoformat() if self.total else None,
            "local_commits": sum(self.hours) if self.hours is not None else None,
            "opened": self.pulls,
            "chapter": "public projects" if self.projects else "active months",
            "featured": self.table,
        }
