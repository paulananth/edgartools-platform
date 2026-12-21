#!/usr/bin/env python3
"""Grade AutoOntology: ask it the declared questions and compare each answer with the rows the store gives.

Run from a checkout with the rules assembled, in its environment:
  PYTHONPATH=. uv run python <this file> --url <AutoOntology's address> --out <a private folder> [--only <words of a question>]

The questions are `ontology_questions` in `destination/ontology/questions.yaml`. The sourced duty file is a read-only login to the data store;
the token is the one the feed saved. Changes nothing. Prints each question as declared and its verdict; the answers, which hold data, go to `--out`.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import importlib.util
import json
import os
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

import sqlalchemy as sa

SKILLS = Path(__file__).resolve().parents[2]
CLOSE = Decimal("0.001")  # an answer may round


def site_client():
    spec = importlib.util.spec_from_file_location("catalog_feed_apply", SKILLS / "auto-ontology/scripts/catalog-feed-apply.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def answer_of(stream):
    """{text, sql, rows} of a chat stream's result, or None when it holds none."""
    events = [json.loads(line[5:]) for line in stream.splitlines() if line.startswith("data:") and '"answer"' in line]
    results = [each["answer"] for each in events if each.get("type") == "result"]
    if not results:
        return None
    held = results[-1]
    parts = [json.loads(part) for part in held.get("sql_response_from_db") or []]
    return {"text": held.get("response") or "", "sql": held.get("sql_code") or "", "rows": [row for part in parts for row in part]}


def same(one, other):
    if one is None or other is None:
        return one is other
    try:
        left, right = Decimal(str(one)), Decimal(str(other))
        return abs(left - right) <= CLOSE * abs(left)
    except InvalidOperation:
        return str(one).strip().casefold() == str(other).strip().casefold()


def verdict(question, wanted, answer):
    """right, wrong, silent on coverage, or no answer. Each wanted row must be a different row of the answer, and the answer holds no other row.
    An answer with no query is no answer, unless the question declines and the answer says why: AutoOntology gives the same words
    when its model fails as when it finds nothing to query."""
    says = question.get("says")
    told = answer is not None and (not says or any(each.casefold() in answer["text"].casefold() for each in says))
    if answer is None:
        return "no answer"
    if question.get("declines"):
        valued = any(value is not None for row in answer["rows"] for value in row.values())
        return "wrong" if valued else "right" if told else "no answer"
    if not answer["sql"]:
        return "no answer"
    left = [list(row.values()) for row in answer["rows"]]
    for row in wanted:
        match = next((each for each in left if all(any(same(value, held) for held in each) for value in row)), None)
        if match is None:
            return "wrong"
        left.remove(match)
    if left:
        return "wrong"
    return "right" if told else "silent on coverage"


def expected(engine, question):
    """(the question with its subject, the rows the store gives). `pick` finds the subject, so no name is declared."""
    with engine.connect() as store:
        subject = dict(store.execute(sa.text(question["pick"])).mappings().one()) if question.get("pick") else {}
        rows = [tuple(row) for row in store.execute(sa.text(question["sql"]), subject)] if question.get("sql") else None
    return question["question"].format(**subject), rows


def graded(engine, site, refused, question):
    began = time.monotonic()
    result = {"question": question["question"], "view": question["view"]}
    try:
        asked, wanted = expected(engine, question)
    except sa.exc.SQLAlchemyError as error:  # its message can hold the address
        return result | {"verdict": f"not measured ({type(error).__name__})"}
    try:
        answer = answer_of(site.call("POST", "/api/chat/completions", {"question": asked}, timeout=500))
    except (refused, ValueError) as error:
        answer, result["error"] = None, type(error).__name__
    return result | {"verdict": verdict(question, wanted, answer), "seconds": round(time.monotonic() - began), "asked": asked, "expected": wanted, "answer": answer}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=os.environ.get("AUTO_ONTOLOGY_URL"), help="AutoOntology's web address (AUTO_ONTOLOGY_URL)")
    parser.add_argument("--out", required=True, type=Path, help="A private folder for the answers")
    parser.add_argument("--only", default="", help="Ask only the questions that hold these words")
    parser.add_argument("--at-once", type=int, default=3, help="Questions asked at the same time")
    args = parser.parse_args(argv)
    from bezalel.database_connections import configured, store_engine, url_variable
    from bezalel.rules import files

    feed = site_client()
    lacking = [*([] if args.url else ["AUTO_ONTOLOGY_URL"]), *([] if configured("silver") else [url_variable("silver")])]
    if lacking:
        sys.exit(f"Set {' and '.join(lacking)} first")
    if not feed.TOKEN.exists():
        sys.exit("No token: run `catalog-feed-apply.py token` in your own terminal first")
    questions = [each for each in files.combined(files.ROOT.parent / "destination/ontology/questions.yaml")["ontology_questions"] if args.only.casefold() in each["question"].casefold()]
    if not questions:
        sys.exit("No declared question holds those words")
    try:
        engine, site = store_engine("silver"), feed.Site(args.url, feed.TOKEN.read_text().strip())
        with concurrent.futures.ThreadPoolExecutor(args.at_once) as pool:
            results = list(pool.map(lambda each: graded(engine, site, feed.Refused, each), questions))
    except Exception as error:  # a driver's message can hold the address
        sys.exit(f"Stopped ({type(error).__name__})")
    feed.private(args.out / "answers.json", json.dumps(results, indent=1, default=str))
    for each in results:
        print(f"{each['verdict']:<20} {each.get('seconds', 0):>4} s  {each['view']}: {each['question']}")
    right = sum(each["verdict"] == "right" for each in results)
    print(f"{right} of {len(results)} right")
    if any(each["verdict"] == "no answer" for each in results):
        print("A question with no answer is not graded: AutoOntology's log says whether its model failed (a 429 is a usage limit)")
    return 0 if right == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
