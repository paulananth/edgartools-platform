"""What each question asked of an app cost in model calls: the app's question log joined on time with the gateway's usage.jsonl.

Run with: uv run --no-project --with sqlalchemy --with 'psycopg[binary]' python question_cost.py --auto-env <AutoOntology's .env> [--since YYYY-MM-DD]

AutoOntology keeps one row a question (`frontend.conversation_analytics`: when it was asked and answered, from which source); the gateway
keeps one line a model call with no question named. An attempt belongs to the question whose window, asked to answered, holds its start.
An attempt inside two questions' windows is shared: it is counted apart, never split, so a question asked beside another shows its own
calls only. Ask one question at a time (`ask_questions.py --at-once 1`) for an exact cost. Reads AutoOntology's database read-only and
prints no question's answer.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gateway import ET, USAGE  # noqa: E402

QUESTIONS = """SELECT id, source, question, question_timestamp AS asked, response_timestamp AS answered
               FROM frontend.conversation_analytics WHERE question_timestamp >= :since ORDER BY question_timestamp"""


def attempts(lines: list[str]) -> tuple[list[dict], int]:
    """The gateway's lines, each with its start as a time; a line cut short is counted, not read."""
    rows, unread = [], 0
    for line in lines:
        try:
            row = json.loads(line)
            row["start"] = datetime.fromisoformat(row["at"])
            rows.append(row)
        except (ValueError, KeyError, TypeError):
            unread += 1
    return rows, unread


def cost(questions: list[dict], rows: list[dict], kept_from: datetime) -> tuple[list[dict], dict]:
    """Each answered question with the attempts only its window holds; and the attempts no question or several hold. A question asked
    before the gateway kept its first call (`kept_from`) went to its models some other way: it is counted, never costed at nothing."""
    answered = [q for q in questions if q["answered"] is not None and q["asked"] >= kept_from]
    held = {q["id"]: [] for q in answered}
    shared = {q["id"]: 0 for q in answered}
    outside, in_several = 0, 0
    for row in rows:
        owners = [q["id"] for q in answered if q["asked"] <= row["start"] <= q["answered"]]
        if len(owners) == 1:
            held[owners[0]].append(row)
        elif owners:
            in_several += 1
            for owner in owners:
                shared[owner] += 1
        else:
            outside += 1
    report = []
    for q in answered:
        mine = held[q["id"]]
        priced = [Decimal(r["api_cost"]) for r in mine if r.get("api_cost") is not None]
        report.append({
            "asked": q["asked"], "source": q["source"], "question": q["question"],
            "seconds": round((q["answered"] - q["asked"]).total_seconds(), 1),
            "calls": len({r.get("trace") or id(r) for r in mine}), "attempts": len(mine),
            "tokens_in": sum(r["tokens_in"] for r in mine), "tokens_out": sum(r["tokens_out"] for r in mine),
            "cost": sum((Decimal(str(r.get("cost") or 0)) for r in mine), Decimal(0)),
            "api_cost": sum(priced, Decimal(0)) if priced or not mine else None,
            "models": sorted({r["model"] for r in mine}), "shared": shared[q["id"]]})
    unanswered = sum(q["answered"] is None for q in questions)
    return report, {"unanswered": unanswered, "before": len(questions) - len(answered) - unanswered, "outside": outside, "in_several": in_several}


def show(report: list[dict], rest: dict, unread: int) -> None:
    for q in report:
        price = "n/a" if q["api_cost"] is None else f"${q['api_cost']:.4f}"
        note = f"  shared attempts not counted {q['shared']}" if q["shared"] else ""
        print(f"{q['asked'].astimezone(ET):%Y-%m-%d %H:%M:%S}  {q['source']:<6} {q['seconds']:>7}s  calls {q['calls']}  attempts {q['attempts']}  "
              f"tokens in {q['tokens_in']}  out {q['tokens_out']}  cost ${q['cost']:.4f}  at API price {price}  "
              f"{','.join(q['models']) or '-'}{note}  {q['question'][:80]!r}")
    exact = [q for q in report if not q["shared"] and q["api_cost"] is not None]
    if exact:
        prices = [q["api_cost"] for q in exact]
        print(f"questions answered {len(report)}, costed alone {len(exact)}: at API price median ${statistics.median(prices):.4f}, "
              f"total ${sum(prices):.4f}; seconds median {statistics.median(q['seconds'] for q in exact)}")
    print(f"questions not answered {rest['unanswered']}, asked before the gateway kept calls {rest['before']}; attempts in no question {rest['outside']}, in several {rest['in_several']}"
          + (f"; lines not read {unread}" if unread else ""))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--auto-env", required=True, type=Path, help="AutoOntology's own .env (its database login, never printed)")
    parser.add_argument("--since", type=date.fromisoformat, default=datetime.now(ET).date(), help="the first ET day, YYYY-MM-DD (default today)")
    args = parser.parse_args()
    if not USAGE.exists():
        sys.exit(f"no call kept yet: {USAGE} is written by a gateway started with `up`")
    import sqlalchemy as sa
    since = datetime.combine(args.since, datetime.min.time(), ET)
    try:
        env = dict(item.split("=", 1) for item in subprocess.run(
            ["bash", "-c", 'set -ae; source "$1" >/dev/null; env -0', "env", str(args.auto_env.expanduser())],
            capture_output=True, check=True, text=True).stdout.split("\0") if "=" in item)
        url = sa.URL.create("postgresql+psycopg", username=env["POSTGRES_USER"], password=env["POSTGRES_PASSWORD"],
                            host=env["POSTGRES_HOST"], port=int(env["POSTGRES_PORT"]), database=env["POSTGRES_DATABASE"])
        engine = sa.create_engine(url, connect_args={"connect_timeout": 10, "options": "-c default_transaction_read_only=on"})
        with engine.connect() as connection:
            questions = [dict(row._mapping) for row in connection.execute(sa.text(QUESTIONS), {"since": since})]
    except Exception as error:  # a driver's message can quote the login
        sys.exit(f"could not read AutoOntology's questions: {type(error).__name__}")
    rows, unread = attempts(USAGE.read_text().splitlines())
    if not rows:
        sys.exit(f"no call kept in {USAGE}")
    kept_from = min(r["start"] for r in rows)
    show(*cost(questions, [r for r in rows if r["start"] >= since], kept_from), unread)


if __name__ == "__main__":
    main()
