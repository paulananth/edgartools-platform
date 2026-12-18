#!/usr/bin/env python3
"""Where a load's time went, from its state file alone: each subpipeline's seconds, documents and rate a delivery, each finish build's
seconds and exit, the lanes' idle time and the seven wastes' signals, every figure measured in this run.

    run_report.py --run <RUN label> [--lanes N]       the state file `chain-<RUN>.log` in the load's logs folder (`LOGS`)
    run_report.py --file <state file> [--lanes N]

Read-only; it prints counts and times, never a value from the data. A running load reports up to its last line.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path

LINE = re.compile(r"^(\d\d-\d\d \d\d:\d\d:\d\d) ET (.*)$")
DONE = re.compile(r"^(\S+) done: Done: (\d+) documents loaded, (\d+) already loaded before(?:, in (\d+) deliveries)?")
TAKEN = re.compile(r"^(\S+) taken by lane (\S+)$")
BUILD_START = re.compile(r"^(\S+) start$")
BUILD_END = re.compile(r"^(\S+) rc=(-?\d+)$")
SIGNS = ("refused", " failed", " stopped:")


def stamp(text: str) -> datetime:
    return datetime.strptime("2000-" + text, "%Y-%m-%d %H:%M:%S")


def read(lines: list[str], lanes: int | None = None) -> dict:
    """The run's measurements from its state file's lines."""
    begin = end = None
    taken: dict[str, tuple[datetime, int]] = {}
    done: dict[str, tuple[datetime, int, int, int | None]] = {}
    signs: list[str] = []
    started: dict[str, datetime] = {}
    ended: dict[str, tuple[datetime, int]] = {}
    for line in lines:
        found = LINE.match(line)
        if not found:
            continue
        when, text = stamp(found.group(1)), found.group(2)
        end = when
        if text == "load begins":
            begin = begin or when
        elif m := TAKEN.match(text):
            taken[m.group(1)] = (when, int(m.group(2)) if m.group(2).isdigit() else 0)
        elif m := DONE.match(text):
            done[m.group(1)] = (when, int(m.group(2)), int(m.group(3)), int(m.group(4)) if m.group(4) else None)
        elif m := BUILD_START.match(text):
            started[m.group(1)] = when
        elif m := BUILD_END.match(text):
            ended[m.group(1)] = (when, int(m.group(2)))
        elif any(sign in text for sign in SIGNS):
            signs.append(text)
    begin = begin or min((t for t, _ in taken.values()), default=end)
    rows = []
    for name, (start, lane) in taken.items():
        stop, new, already, deliveries = done.get(name, (end, 0, 0, None))
        seconds = int((stop - start).total_seconds())
        rows.append({"name": name, "lane": lane, "seconds": seconds, "new": new, "already": already, "deliveries": deliveries,
                     "seconds_a_delivery": round(seconds / deliveries) if deliveries else None,
                     "waited": int((start - begin).total_seconds()), "running": name not in done})
    rows.sort(key=lambda row: -row["seconds"])
    wall = int((end - begin).total_seconds()) if begin and end else 0
    lanes = lanes or max((row["lane"] for row in rows), default=0)
    busy = sum(row["seconds"] for row in rows)
    finished = [row for row in rows if not row["running"]]
    empty = sum(row["seconds"] for row in finished if row["new"] == 0)
    total = sum(row["seconds"] for row in finished)
    waste = {"over-processing": f"{empty} of {total} subpipeline seconds ({round(100 * empty / total) if total else 0}%) "
                                "loaded no new document",
             "defects": signs + [f"{row['name']} loaded {row['new']} new documents" for row in finished if row["new"]],
             "waiting": f"{max(0, lanes * wall - busy)} lane seconds of {lanes * wall} held no subpipeline"}
    finish = [{"name": name, "seconds": int(((ended[name][0] if name in ended else end) - start).total_seconds()),
               "rc": ended[name][1] if name in ended else None} for name, start in started.items()]
    return {"wall": wall, "lanes": lanes, "busy": busy, "idle": max(0, lanes * wall - busy), "subpipelines": rows, "finish": finish,
            "longest": rows[0]["name"] if rows else None, "wastes": waste}


def say(report: dict) -> str:
    out = [f"{report['wall']} s wall, {report['lanes']} lanes: {report['busy']} lane seconds held a subpipeline, {report['idle']} held none; "
           f"longest {report['longest']}", "", "seconds  waited  new/already  deliveries  s/delivery  subpipeline"]
    for row in report["subpipelines"]:
        out.append(f"{row['seconds']:7d}  {row['waited']:6d}  {row['new']}/{row['already']}  {row['deliveries'] or '-'}  "
                   f"{row['seconds_a_delivery'] or '-'}  {row['name']}{' (running)' if row['running'] else ''}")
    if report["finish"]:
        out += ["", "seconds  exit  finish build"]
        out += [f"{row['seconds']:7d}  {'running' if row['rc'] is None else row['rc']:>4}  {row['name']}" for row in report["finish"]]
    out += ["", *(f"{name}: {', '.join(value) if isinstance(value, list) else value}" for name, value in report["wastes"].items() if value)]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run_report.py", description="Where a load's time went.")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--run", help="the load's RUN label")
    where.add_argument("--file", type=Path, help="the load's state file")
    parser.add_argument("--lanes", type=int, help="the lanes the load had (default: the highest lane seen)")
    args = parser.parse_args(argv)
    logs = Path(os.environ.get("LOGS") or Path.home() / ".local/share/edgartools/load-logs")
    path = args.file or logs / f"chain-{args.run}.log"
    if not path.exists():
        print(f"no state file {path}", file=sys.stderr)
        return 1
    print(say(read(path.read_text().splitlines(), args.lanes)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
