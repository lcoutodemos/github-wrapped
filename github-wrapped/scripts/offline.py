"""Build story.json from a contribution export and optional local Git history, without GitHub access.

The export can be a CSV with date and count columns, or JSON holding a list of
{"date", "contributionCount" or "count"} objects at any depth. Rows that carry GitHub's own
level are kept as they are. Counts without levels are shaded the way GitHub does it:
quartiles of the active days' counts. The thresholds are printed so they can be disclosed.
"""

import argparse
import csv
import json
from datetime import date
from pathlib import Path

from collect import LEVELS, hours
from stats import Year, dates, require

DATE_KEYS = ("date", "day")
COUNT_KEYS = ("contributionCount", "count", "contributions", "n")
LEVEL_KEYS = ("contributionLevel", "level")


def pick(row, keys):
    for k in keys:
        if k in row and row[k] not in (None, ""):
            return row[k]
    return None


def level_of(value):
    if value is None:
        return None
    if isinstance(value, str) and value in LEVELS:
        return LEVELS.index(value)
    return int(value)


def rows_from_json(node, found):
    if isinstance(node, dict):
        if pick(node, DATE_KEYS) is not None and pick(node, COUNT_KEYS) is not None:
            found.append(node)
        else:
            for v in node.values():
                rows_from_json(v, found)
    elif isinstance(node, list):
        for v in node:
            rows_from_json(v, found)
    return found


def read(path):
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf8") as f:
            raw = list(csv.DictReader(f))
    else:
        raw = rows_from_json(json.loads(path.read_text(encoding="utf8")), [])
    require(raw, "No date and count rows found in the export")
    out = {}
    for r in raw:
        d = date.fromisoformat(str(pick(r, DATE_KEYS))[:10]).isoformat()
        require(d not in out, f"{d} appears twice in the export")
        out[d] = (int(pick(r, COUNT_KEYS)), level_of(pick(r, LEVEL_KEYS)))
    return out


def quartiles(counts):
    active = sorted(n for n in counts if n > 0)
    if not active:
        return []
    return [active[min(len(active) - 1, (len(active) * q) // 4)] for q in (1, 2, 3)]


def shade(n, cuts):
    if n == 0:
        return 0
    return 1 + sum(n > c for c in cuts)


def build(opts):
    export = read(opts.calendar)
    span = [d.isoformat() for d in dates(opts.start, opts.end)]
    missing = [d for d in span if d not in export]
    require(
        not missing or opts.fill_missing,
        f"The export lacks {len(missing)} day(s) in the range, first {missing[0] if missing else ''}. "
        "Get a complete export, or pass --fill-missing only if the user confirms those days had no activity",
    )
    counts = [export.get(d, (0, 0))[0] for d in span]
    given = [export.get(d, (0, 0))[1] for d in span]
    cuts = quartiles(counts)
    keep = all(l is not None for l in given)
    days = [[d, n, l if keep else shade(n, cuts)] for d, n, l in zip(span, counts, given)]
    doc = {"from": opts.start, "to": opts.end, "days": days, "projects": []}
    if opts.repo:
        doc["hours"] = hours(opts.repo, opts.email, opts.start, opts.end)
    Year(doc)
    return doc, (None if keep else cuts), len(missing)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--calendar", type=Path, required=True, help="CSV or JSON contribution export")
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--repo", action="append", type=Path, default=[])
    p.add_argument("--email", action="append", default=[])
    p.add_argument("--fill-missing", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    o = p.parse_args()
    if o.out.exists():
        p.error("Use a new output path")
    doc, cuts, filled = build(o)
    with o.out.open("x", encoding="utf8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
    if cuts is not None:
        span = lambda a, b: str(a) if a == b else f"{a} to {b}"
        bands = ", ".join(
            [span(1, cuts[0]), span(cuts[0] + 1, cuts[1]), span(cuts[1] + 1, cuts[2]), f"more than {cuts[2]}"]
        )
        print(f"Levels derived from quartiles of active days: {bands}. Tell the user.")
    if filled:
        print(f"Filled {filled} missing day(s) with zero, as the user confirmed.")
    print(json.dumps(Year(doc).summary(), ensure_ascii=False))
