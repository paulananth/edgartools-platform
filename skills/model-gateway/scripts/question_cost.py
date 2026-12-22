"""What each question asked of an app cost in model calls: the app's question log joined on time with the gateway's usage.jsonl.

Run with: uv run --no-project --with sqlalchemy --with 'psycopg[binary]' python question_cost.py --auto-env <AutoOntology's .env> [--since YYYY-MM-DD]

AutoOntology keeps one row a question (`frontend.conversation_analytics`: when it was asked and answered, from which source); the gateway
keeps one line a model attempt with no question named. A call, all its attempts, belongs to the question whose window, asked to answered,
holds them. A call inside two questions' windows is shared: it is counted apart, never split, so a question asked beside another shows its
own calls only. Ask one question at a time (`ask_questions.py --at-once 1`) for an exact cost. Reads AutoOntology's database read-only and
prints no question's answer.
"""

from __future__ import annotations

import argparse
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gateway import ET, USAGE, read_usage  # noqa: E402

QUESTIONS = """SELECT id, source, question, question_timestamp AS asked, response_timestamp AS answered
               FROM frontend.conversation_analytics WHERE question_timestamp >= :since ORDER BY question_timestamp"""


def cost(questions: list[dict], rows: list[dict], kept_from: datetime, report_from: datetime) -> tuple[list[dict], dict]:
    """The questions asked from `report_from`, each with the calls only its window holds, and what could not be costed.

    A call (its attempts, one `trace`) belongs to the questions whose windows, asked to answered, hold one of its attempts' starts; an
    unanswered question's window has no end, and a question asked before `report_from` still holds its window. A call two questions
    hold is shared: counted apart, never split. A question asked before the gateway's first kept call (`kept_from`) went to its models
    another way, and one with no call kept is counted, never costed at nothing; a price is given only when every attempt has one."""
    if any(q["asked"].tzinfo is None or (q["answered"] and q["answered"].tzinfo is None) for q in questions):
        raise ValueError("a question's time has no time zone")
    calls = defaultdict(list)
    for row in rows:
        calls[row.get("trace") or id(row)].append(row)
    held, shared = defaultdict(list), defaultdict(int)
    outside = in_several = 0
    for attempts in calls.values():
        owners = {q["id"] for q in questions for r in attempts if q["asked"] <= r["start"] and (q["answered"] is None or r["start"] <= q["answered"])}
        if len(owners) == 1:
            held[owners.pop()].extend(attempts)
        elif owners:
            in_several += len(attempts)
            for owner in owners:
                shared[owner] += len(attempts)
        else:
            outside += len(attempts)
    reported = [q for q in questions if q["asked"] >= report_from]
    answered = [q for q in reported if q["answered"] is not None and q["asked"] >= kept_from]
    report = []
    for q in answered:
        mine = held[q["id"]]
        prices = [r.get("api_cost") for r in mine]
        report.append({
            "asked": q["asked"], "source": q["source"], "question": q["question"],
            "seconds": round((q["answered"] - q["asked"]).total_seconds(), 1),
            "calls": len({r.get("trace") or id(r) for r in mine}), "attempts": len(mine),
            "tokens_in": sum(r["tokens_in"] for r in mine), "tokens_out": sum(r["tokens_out"] for r in mine),
            "cost": sum((Decimal(str(r.get("cost") or 0)) for r in mine), Decimal(0)),
            "api_cost": sum(Decimal(p) for p in prices) if prices and None not in prices else None,
            "models": sorted({r["model"] for r in mine}), "shared": shared[q["id"]]})
    unanswered = sum(q["answered"] is None for q in reported)
    return report, {"unanswered": unanswered, "before": len(reported) - len(answered) - unanswered,
                    "no_call": sum(not q["attempts"] and not q["shared"] for q in report), "outside": outside, "in_several": in_several}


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
    print(f"questions not answered {rest['unanswered']}, asked before the gateway kept calls {rest['before']}, with no call kept {rest['no_call']}; attempts in no question {rest['outside']}, in several {rest['in_several']}"
          + (f"; lines not read {unread}" if unread else ""))


def costed(auto_env: Path, first_day: date) -> tuple[list[dict], dict, int]:
    """`cost` of the questions asked from this ET day, read from AutoOntology's log and the gateway's calls, and how many lines were not read."""
    if not USAGE.exists():
        sys.exit(f"no call kept yet: {USAGE} is written by a gateway started with `up`")
    import sqlalchemy as sa
    since = datetime.combine(first_day, datetime.min.time(), ET)
    window_from = since - timedelta(days=1)  # a question asked the day before can still hold calls of this one
    try:
        env = dict(item.split("=", 1) for item in subprocess.run(
            ["bash", "-c", 'set -ae; source "$1" >/dev/null; env -0', "env", str(auto_env.expanduser())],
            capture_output=True, check=True, text=True).stdout.split("\0") if "=" in item)
        url = sa.URL.create("postgresql+psycopg", username=env["POSTGRES_USER"], password=env["POSTGRES_PASSWORD"],
                            host=env["POSTGRES_HOST"], port=int(env["POSTGRES_PORT"]), database=env["POSTGRES_DATABASE"])
        engine = sa.create_engine(url, connect_args={"connect_timeout": 10, "options": "-c default_transaction_read_only=on"})
        with engine.connect() as connection:
            questions = [dict(row._mapping) for row in connection.execute(sa.text(QUESTIONS), {"since": window_from})]
    except Exception as error:  # a driver's message can quote the login
        sys.exit(f"could not read AutoOntology's questions: {type(error).__name__}")
    rows, unread = read_usage(USAGE.read_text().splitlines())
    if not rows:
        sys.exit(f"no call kept in {USAGE}")
    kept_from = min(r["start"] for r in rows)
    return *cost(questions, [r for r in rows if r["start"] >= window_from], kept_from, since), unread


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--auto-env", required=True, type=Path, help="AutoOntology's own .env (its database login, never printed)")
    parser.add_argument("--since", type=date.fromisoformat, default=datetime.now(ET).date(), help="the first ET day, YYYY-MM-DD (default today)")
    args = parser.parse_args()
    show(*costed(args.auto_env, args.since))


if __name__ == "__main__":
    main()
