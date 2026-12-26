"""What each captured family should hold, and which periods it lacks.

A family is one captured folder and the deliveries in it. Its source's `capture.yaml` states its `coverage` once, however many
sources read it, for each `folder` it names (one, or a list):

    coverage:
      folders: "daily-*"        the deliveries, by name; a name holds its period (20261130, 202611 or 2026q3)
      every: business day       or month, quarter, or newest (each delivery replaces the one before)
      first: "20261130"         the first period the platform holds (not for newest)
      last: "20261130"          the last one, of a capture that ends; a capture that goes on states none
      due_days: 10              days after a period ends until it is due; for newest, the days the latest may be old.
                                A business day is due at 06:00 New York time the next day, and states none
      before: <ticket>          the history before `first` is open, in this ticket
      known: [{from: "20261207", to: "20261218", ticket: <ticket>}]    missing periods a ticket holds; for newest,
                                the days on which one was due, so the latest is too old only until `to` is

    missing(captures, families, now)     each due period with no complete folder, with its ticket when one holds it
    told(missing)                        the same, one line for each folder pattern and ticket
"""
from __future__ import annotations

import re
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import capture_folders

NEW_YORK = ZoneInfo("America/New_York")
DUE_HOUR = 6
MONDAY, THURSDAY = 0, 3
NAMED = {"business day": r"\d{8}", "month": r"\d{4}(?:0[1-9]|1[0-2])", "quarter": r"\d{4}q[1-4]", "newest": r"\d{8}"}
KEYS = {"folders", "every", "first", "last", "due_days", "before", "known"}


def federal_holidays(year: int) -> set[date]:
    """The days of a year on which a US federal holiday is observed: a fixed date on the Friday before a Saturday or the
    Monday after a Sunday, so the next year's New Year's Day on a Saturday is observed on this year's December 31."""
    def nth(month: int, weekday: int, n: int) -> date:
        first = date(year, month, 1)
        return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))

    def last(month: int, weekday: int) -> date:
        end = date(year, month + 1, 1) - timedelta(days=1)
        return end - timedelta(days=(end.weekday() - weekday) % 7)

    def observed(day: date) -> date:
        return day + timedelta(days={5: -1, 6: 1}.get(day.weekday(), 0))

    fixed = [(1, 1), (7, 4), (11, 11), (12, 25), *([(6, 19)] if year >= 2021 else [])]
    days = ({observed(date(year, month, day)) for month, day in fixed} | {observed(date(year + 1, 1, 1))}
            | {nth(1, MONDAY, 3), nth(2, MONDAY, 3), last(5, MONDAY), nth(9, MONDAY, 1), nth(10, MONDAY, 2), nth(11, THURSDAY, 4)})
    return {day for day in days if day.year == year}


def business_day(day: date) -> bool:
    return day.weekday() < 5 and day not in federal_holidays(day.year)


def latest_due(now: datetime) -> date:
    """The latest date whose index is due: a date's index is due at 06:00 New York time the next day."""
    return (now.astimezone(NEW_YORK) - timedelta(hours=DUE_HOUR)).date() - timedelta(days=1)


def names_period(period, every: str) -> bool:
    """Whether a text is a period as the folders name one: a real day, month or quarter."""
    if not isinstance(period, str) or not re.fullmatch(NAMED[every], period):
        return False
    try:
        return len(period) < 8 or bool(datetime.strptime(period, "%Y%m%d"))
    except ValueError:
        return False


def checked(stated: dict, family: str) -> dict:
    """A family's coverage, refused when its periods cannot be computed from it."""
    every = stated.get("every")
    newest, daily, due = every == "newest", every == "business day", stated.get("due_days")
    periods = [*([] if newest else [stated.get("first")]), *([stated["last"]] if "last" in stated else []),
               *(hole.get(end) for hole in stated.get("known", []) for end in ("from", "to"))]
    if (every not in NAMED or set(stated) - KEYS or not stated.get("folders")
            or ("due_days" in stated if daily else type(due) is not int or due < 0)
            or newest and {"first", "last", "before"} & set(stated)
            or not all(names_period(period, every) for period in periods)
            or not all(set(hole) == {"from", "to", "ticket"} for hole in stated.get("known", []))):
        raise ValueError(f"{family}: a coverage states {sorted(KEYS)}: folders and every ({', '.join(NAMED)}), first and each known "
                         "hole's from, to and ticket as the folders name a period, and due_days (a whole number, "
                         "zero or more) unless every is business day")
    return stated


def families(sources: Path) -> dict[str, dict]:
    """{family: its coverage}, from each source's capture file that states one, with the folder names its readers leave out and no input lists."""
    from bezalel.rules import files

    found = {}
    for path in sorted(sources.glob("*/capture.yaml")):
        body = files.load(path)
        if "coverage" in body:
            for folder in [body["folder"]] if isinstance(body["folder"], str) else body["folder"]:
                if folder in found:
                    raise ValueError(f"{path}: {folder} states its coverage twice")
                found[folder] = checked(body["coverage"], folder)
    inputs = [entry for path in sources.glob("*/inputs.yaml") for entry in (files.load(path).get("inputs") or {}).values()]
    listed = {entry["folder"] for entry in inputs if "folder" in entry}
    for entry in inputs:
        family = entry.get("folders", "").split("/")[0]
        left_out = {name for name in entry.get("except", ()) if f"{family}/{name}" not in listed}  # another input loads a listed one
        if family in found and left_out:
            found[family] = {**found[family], "except": sorted({*found[family].get("except", ()), *left_out})}
    return found


def expected(stated: dict, now: datetime) -> list[str]:
    """Every period due from the first one to now, oldest first."""
    first, every = stated["first"], stated["every"]
    if every == "business day":
        day, end = datetime.strptime(first, "%Y%m%d").date(), latest_due(now)
        return [f"{one:%Y%m%d}" for one in (day + timedelta(days=n) for n in range((end - day).days + 1)) if business_day(one)]
    months, last = (1, int(first[4:])) if every == "month" else (3, 3 * int(first[5:]))
    due, found, year = now.astimezone(NEW_YORK).date() - timedelta(days=stated["due_days"]), [], int(first[:4])
    while date(year, last, monthrange(year, last)[1]) <= due:
        found.append(f"{year}{last:02}" if every == "month" else f"{year}q{last // 3}")
        year, last = (year, last + months) if last + months <= 12 else (year + 1, months)
    return found


def held_by(stated: dict, period: str) -> dict:
    """The ticket that holds a missing period, as {"ticket": it}, or {} when none does."""
    return next(({"ticket": hole["ticket"]} for hole in stated.get("known", []) if hole["from"] <= period <= hole["to"]), {})


def missing(captures: str | Path, families: dict[str, dict], now: datetime) -> list[dict]:
    """Each due period with no complete folder: its family's `folders`, the `period`, and the `ticket` that holds it, if any."""
    found = []
    for family, stated in sorted(families.items()):
        folders = f"{family}/{stated['folders']}"
        names = [folder.rpartition("/")[2] for folder in capture_folders.complete(captures, folders)]
        held = {named[0] for name in names if name not in stated.get("except", ())
                and (named := re.search(rf"(?<!\d){NAMED[stated['every']]}(?!\d)", name))}
        if stated["every"] == "newest":
            oldest = f"{now.astimezone(NEW_YORK).date() - timedelta(days=stated['due_days']):%Y%m%d}"
            if max(held, default="") < oldest:
                found.append({"folders": folders, "period": f"newest is {max(held, default='none')}", **held_by(stated, oldest)})
            continue
        if "before" in stated:
            found.append({"folders": folders, "period": f"before {stated['first']}", "ticket": stated["before"]})
        for period in expected(stated, now):
            if period not in held and period <= stated.get("last", period):
                found.append({"folders": folders, "period": period, **held_by(stated, period)})
    return found


def told(missing: list[dict]) -> list[dict]:
    """The missing periods of each folder pattern and ticket together: each by name, or their number and span past a dozen."""
    grouped: dict[tuple, list[str]] = {}
    for each in missing:
        grouped.setdefault((each["folders"], each.get("ticket")), []).append(each["period"])
    return [{"folders": folders, "ticket": ticket, "count": len(periods),
             "periods": ", ".join(periods) if len(periods) <= 12 else f"{len(periods)} from {periods[0]} to {periods[-1]}"}
            for (folders, ticket), periods in grouped.items()]
