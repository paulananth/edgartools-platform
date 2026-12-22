#!/usr/bin/env python3
"""One private web page of the graded question runs: each run's verdicts, and each question's answer beside the rows the store gave.

Run from a checkout with the rules assembled:
  PYTHONPATH=. uv run --extra mdm python <this file> <the private folder of runs> [--auto-env <AutoOntology's .env>]

Reads every file `ask_questions.py --out` wrote under the folder and writes `dashboard.html` there, readable by its owner only. The page
holds data and needs no server; a masked identifier is masked in it. With --auto-env each question has its model calls and cost
(`question_cost.py`, model-gateway). It asks AutoOntology nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "model-gateway/scripts")]
import ask_questions  # noqa: E402
import question_cost  # noqa: E402

PLACE = "__RUNS__"
SLACK = timedelta(minutes=1)  # between a run's last answer and its file


def runs(folder):
    """([each run, oldest first], [the files that hold none]). A run is a list of graded questions; its time is its file's."""
    found, other = [], []
    for path in sorted(folder.rglob("*.json")):
        try:
            results = json.loads(path.read_text())
        except ValueError:
            results = None
        if isinstance(results, list) and results and all(isinstance(each, dict) and "verdict" in each for each in results):
            found.append({"name": str(path.relative_to(folder).with_suffix("")), "results": results,
                          "written": datetime.fromtimestamp(path.stat().st_mtime, question_cost.ET)})
        else:
            other.append(path.name)
    return sorted(found, key=lambda run: run["written"]), other


def add_costs(found, report):
    """Give each result the cost of its question as asked in its own run. A run ends when its file is written and lasts no longer than its
    questions' seconds together, nor since before the last run ended, so the same question asked in another run is not taken for it."""
    ended = None
    for run in found:
        began = run["written"] - timedelta(seconds=sum(each.get("seconds") or 0 for each in run["results"])) - SLACK
        began, ended = max(began, ended or began), run["written"]
        asked = {row["question"]: row for row in report if began <= row["asked"] <= run["written"]}
        for each in run["results"]:
            row = asked.get(each.get("asked"))
            if row and (row["attempts"] or row["shared"]):
                each["cost"] = {name: row[name] for name in ("calls", "tokens_in", "tokens_out", "api_cost", "models", "shared")}


def page(found):
    """The page with the runs in it. No text of an answer can end the data's element."""
    shown = [{"name": run["name"], "written": f"{run['written']:%Y-%m-%d %H:%M} ET", "results": ask_questions.masked(run["results"])} for run in found]
    data = json.dumps(shown, default=str, ensure_ascii=False).replace("<", "\\u003c")
    return (HERE / "question_dashboard.html").read_text().replace(PLACE, data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="The private folder `ask_questions.py --out` writes to; folders inside it are read too")
    parser.add_argument("--auto-env", type=Path, help="AutoOntology's own .env, to add each question's cost (its login is never printed)")
    args = parser.parse_args(argv)
    found, other = runs(args.folder)
    if not found:
        sys.exit(f"No graded run under {args.folder}")
    if args.auto_env:
        add_costs(found, question_cost.costed(args.auto_env, found[0]["written"].date() - timedelta(days=1))[0])
    out = args.folder / "dashboard.html"
    ask_questions.site_client().private(out, page(found))
    results = [each for run in found for each in run["results"]]
    print(f"{out}: {len(found)} runs, {len(results)} questions, {sum('cost' in each for each in results)} with their model calls")
    if other:
        print(f"Not a graded run, left out: {', '.join(other)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
