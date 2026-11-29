"""Fetch the contribution calendar and the card's stats into cache/data.json.

With PROFILE_TOKEN or GITHUB_TOKEN set (the Action) it asks the GraphQL API.
Without a token (a local preview) it reads the public profile pages instead;
that path cannot tell private contributions apart, so "private" is left empty.
"""

import datetime as dt
import html
import json
import os
import re
import urllib.request

from profile import DATA, LOGIN

TOKEN = (os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
UA = {"User-Agent": "profile-readme-builder"}
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
          "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}

QUERY = """
query($login: String!, $from: DateTime, $to: DateTime) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    contributionsCollection(from: $from, to: $to) {
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
  }
}
"""


def get(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return resp.read().decode("utf-8")


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


# --- GraphQL (token) ---------------------------------------------------------

def graphql(variables):
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN, **variables}}).encode()
    payload = json.loads(get(
        "https://api.github.com/graphql",
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
        data=body,
    ))
    if payload.get("errors"):
        raise SystemExit(json.dumps(payload["errors"], indent=2))
    return payload["data"]["user"]


def weeks_from_graphql(calendar):
    weeks = []
    for week in calendar["weeks"]:
        slots = [None] * 7
        for day in week["contributionDays"]:
            slots[day["weekday"]] = {
                "date": day["date"],
                "count": day["contributionCount"],
                "level": LEVELS[day["contributionLevel"]],
            }
        weeks.append(slots)
    return weeks


def from_api():
    last_year = graphql({})
    calendar = last_year["contributionsCollection"]["contributionCalendar"]
    created = dt.datetime.fromisoformat(last_year["createdAt"].replace("Z", "+00:00"))

    days, private = {}, 0
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    cursor = created.replace(hour=0, minute=0, second=0)
    while cursor < now:
        # One window may span a year at most; end one second before the next
        # starts so no day is counted twice.
        end = min(cursor + dt.timedelta(days=365), now)
        user = graphql({"from": iso(cursor), "to": iso(end - dt.timedelta(seconds=1))})
        coll = user["contributionsCollection"]
        private += coll["restrictedContributionsCount"]
        for week in coll["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                days[day["date"]] = day["contributionCount"]
        cursor = end

    return {
        "since": created.year,
        "followers": last_year["followers"]["totalCount"],
        "year_total": calendar["totalContributions"],
        "weeks": weeks_from_graphql(calendar),
        "days": days,
        "private": private,
    }


# --- Public pages (no token) -------------------------------------------------

CELL = re.compile(r"<td\b[^>]*ContributionCalendar-day[^>]*>", re.S)
ATTR = re.compile(r'([\w-]+)="([^"]*)"')
TIP = re.compile(r'<tool-tip\b[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', re.S)


def scrape(query=""):
    page = get(f"https://github.com/users/{LOGIN}/contributions{query}")
    tips = {k: html.unescape(v) for k, v in TIP.findall(page)}
    days = []
    for tag in CELL.findall(page):
        attrs = dict(ATTR.findall(tag))
        if "data-date" not in attrs:
            continue
        m = re.match(r"\s*([\d,]+) contribution", tips.get(attrs.get("id", ""), ""))
        days.append({
            "date": attrs["data-date"],
            "count": int(m.group(1).replace(",", "")) if m else 0,
            "level": int(attrs.get("data-level", 0)),
        })
    days.sort(key=lambda d: d["date"])
    return days


def weeks_from_days(days):
    weeks, current = [], None
    for day in days:
        weekday = (dt.date.fromisoformat(day["date"]).weekday() + 1) % 7  # Sunday = 0
        if current is None or weekday == 0:
            current = [None] * 7
            weeks.append(current)
        current[weekday] = day
    return weeks


def from_pages():
    user = json.loads(get(f"https://api.github.com/users/{LOGIN}"))
    since = int(user["created_at"][:4])
    last_year = scrape()
    days = {}
    for year in range(since, dt.date.today().year + 1):
        for day in scrape(f"?from={year}-01-01&to={year}-12-31"):
            days[day["date"]] = day["count"]
    return {
        "since": since,
        "followers": user["followers"],
        "year_total": sum(d["count"] for d in last_year),
        "weeks": weeks_from_days(last_year),
        "days": days,
        "private": None,
    }


# --- Stats -------------------------------------------------------------------

def longest_streak(days):
    best = run = 0
    previous = None
    for date in sorted(d for d, c in days.items() if c > 0):
        day = dt.date.fromisoformat(date)
        run = run + 1 if previous and (day - previous).days == 1 else 1
        best = max(best, run)
        previous = day
    return best


def main():
    raw = from_api() if TOKEN else from_pages()
    days = raw.pop("days")
    out = {
        "login": LOGIN,
        "since": raw["since"],
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "calendar": {"total": raw["year_total"], "weeks": raw["weeks"]},
        "stats": {
            "total": sum(days.values()),
            "private": raw["private"],
            "year": raw["year_total"],
            "streak": longest_streak(days),
            "active_days": sum(1 for c in days.values() if c > 0),
            "followers": raw["followers"],
        },
    }
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{'API' if TOKEN else 'pages'}: {len(out['calendar']['weeks'])} weeks, stats {out['stats']}")


if __name__ == "__main__":
    main()
