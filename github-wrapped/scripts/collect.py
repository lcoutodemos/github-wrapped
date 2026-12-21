"""Read a GitHub calendar and optional local author hours into a private working file."""

import argparse
import json
import subprocess
from datetime import date, datetime
from pathlib import Path

from stats import Year, dates, require

QUERY = """query($from: DateTime!, $to: DateTime!) {
  viewer { login contributionsCollection(from:$from,to:$to) {
    totalPullRequestContributions
    contributionCalendar { totalContributions weeks {
      contributionDays { date contributionCount contributionLevel }
    } }
  }}
}"""
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]


def gh(*args):
    return json.loads(subprocess.check_output(["gh", "api", *args], encoding="utf8"))


def hours(repos, emails, start, end):
    addresses = {e.strip().casefold() for e in emails if e.strip()}
    require(addresses, "Specify the author email(s) for these repositories")
    seen, counts = set(), [0] * 24
    for repo in repos:
        # Author dates and offsets follow the work, including travel across time zones.
        text = subprocess.check_output(
            [
                "git",
                "-C",
                str(repo.resolve(strict=True)),
                "log",
                "--all",
                "--no-show-signature",
                "--format=%H%x09%aI%x09%ae",
            ],
            encoding="utf8",
            errors="replace",
        )
        for line in text.splitlines():
            sha, stamp, email = line.split("\t", 2)
            if sha in seen or email.strip().casefold() not in addresses:
                continue
            when = datetime.fromisoformat(stamp)
            if start <= when.date().isoformat() <= end:
                seen.add(sha)
                counts[when.hour] += 1
    return counts


def collect(opts):
    ds = dates(opts.start, opts.end)
    require(ds[-1] <= date.today(), "The reporting period ends in the future")
    response = gh(
        "graphql",
        "-f",
        "query=" + QUERY,
        "-f",
        "from=" + opts.start + "T00:00:00Z",
        "-f",
        "to=" + opts.end + "T23:59:59Z",
    )
    require(not response.get("errors"), "Incomplete GitHub query")
    user = response["data"]["viewer"]
    require(
        user["login"].casefold() == opts.account.casefold(),
        "Active GitHub account differs from requested account",
    )
    c = user["contributionsCollection"]
    cal = c["contributionCalendar"]
    rows = [
        [r["date"], r["contributionCount"], LEVELS.index(r["contributionLevel"])]
        for w in cal["weeks"]
        for r in w["contributionDays"]
        if opts.start <= r["date"] <= opts.end
    ]
    # The contribution calendar leaves out pull requests in private repositories it reports
    # as restricted, so a person who works mostly in private repositories would see a count
    # near zero. Search counts every pull request the signed-in session can see.
    found = gh(
        "-X",
        "GET",
        "search/issues",
        "-f",
        f"q=type:pr author:{user['login']} created:{opts.start}..{opts.end}",
        "-f",
        "per_page=1",
    )
    doc = {
        "from": opts.start,
        "to": opts.end,
        "days": rows,
        "contributions": cal["totalContributions"],
        "pulls": max(found["total_count"], c["totalPullRequestContributions"]),
        "projects": [],
    }
    if opts.repo:
        doc["hours"] = hours(opts.repo, opts.email, opts.start, opts.end)
    if not opts.no_public:
        pages = gh(
            "--paginate", "--slurp", "/user/repos?affiliation=owner&visibility=public&per_page=100"
        )
        items = [
            {"name": r["name"], "stars": r["stargazers_count"], "forks": r["forks_count"]}
            for page in pages
            for r in page
            if not r["fork"]
            and not r["private"]
            and r["visibility"] == "public"
            and r["owner"]["login"].casefold() == opts.account.casefold()
            and r["created_at"][:10] <= opts.end
        ]
        doc["projects"] = sorted(items, key=lambda p: (-p["stars"], -p["forks"], p["name"]))
    Year(doc)
    return doc


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--account", required=True)
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--repo", action="append", type=Path, default=[])
    p.add_argument("--email", action="append", default=[])
    p.add_argument("--no-public", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    o = p.parse_args()
    if o.out.exists():
        p.error("Use a new output path")
    result = collect(o)
    with o.out.open("x", encoding="utf8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(Year(result).summary(), ensure_ascii=False))
