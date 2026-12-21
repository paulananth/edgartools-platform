#!/usr/bin/env python3
"""Ask AutoOntology a question, or grade it on the declared ones.

Run from a checkout, in its environment, with AUTO_ONTOLOGY_URL set (or --url):
  PYTHONPATH=. uv run python <this file> --ask "<question>" [--ask "<question>" ...]    prints each answer, its query and its rows
  PYTHONPATH=. uv run python <this file> --out <a private folder> [--only <words>]      asks the declared questions and grades each

Grading needs the rules assembled and a sourced read-only login to the data store: the declared questions are `ontology_questions` in
`destination/ontology/questions.yaml`, and each answer is compared with the rows the store gives. It prints each question as declared and its
verdict; the answers, which hold data, go to `--out`. The token is the one the feed saved. Changes nothing.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import functools
import http.client
import importlib.util
import json
import os
import re
import sys
import time
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import sqlalchemy as sa

SKILLS = Path(__file__).resolve().parents[2]
CLOSE = Decimal("0.001")  # an answer may round
DENIED = re.compile(r"\b(?:not|no|nothing|never|none)(?: is| are| a)? $", re.IGNORECASE)
AMOUNT = re.compile(r"[$€£] ?\d|\d[\d.,]* ?(?:%|(?:thousand|million|billion|trillion|percent|dollars?|euros?|pounds?|usd|eur|gbp)\b)", re.IGNORECASE)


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


def rounded(whole, held):
    """Whether `held` is this whole amount, or it rounded to four figures or more."""
    return any(held == whole.quantize(Decimal(1).scaleb(place), ROUND_HALF_UP) for place in range(max(whole.adjusted() - 2, 1)))


def same(one, other):
    """Whether the answer's value is the store's: a count is exact, a whole amount may be rounded, a measure is within CLOSE."""
    if one is None or other is None:
        return one is other
    try:
        left, right = Decimal(str(one)), Decimal(str(other))
        if isinstance(one, int):
            return left == right
        return rounded(left, right) if left == left.to_integral_value() else abs(left - right) <= CLOSE * abs(left)
    except InvalidOperation:
        return str(one).strip().casefold() == str(other).strip().casefold()


def paired(wanted, rows):
    """Whether each wanted row has a row of its own among as many rows, in any order."""
    if not wanted or len(wanted) != len(rows):
        return not wanted and not rows
    return any(all(any(same(value, held) for held in row) for value in wanted[0]) and paired(wanted[1:], rows[:at] + rows[at + 1:])
               for at, row in enumerate(rows))


def admits(text, says):
    """Whether the text holds one of these words, not denied: "not partial" admits nothing."""
    return any(not DENIED.search(text[:found.start()]) for each in says for found in re.finditer(re.escape(each), text, re.IGNORECASE))


def verdict(question, wanted, answer):
    """right, wrong, silent on coverage, or no answer. Each wanted row must be a different row of the answer, and the answer holds no other row.
    An answer with no query is no answer, unless the question declines and the answer says why: AutoOntology gives the same words
    when its model fails as when it finds nothing to query."""
    says = question.get("says")
    told = answer is not None and (not says or admits(answer["text"], says))
    if answer is None:
        return "no answer"
    if question.get("declines"):
        valued = AMOUNT.search(answer["text"]) or any(value is not None for row in answer["rows"] for value in row.values())
        return "wrong" if valued else "right" if told else "no answer"
    if not answer["sql"]:
        return "no answer"
    if not paired(wanted, [list(row.values()) for row in answer["rows"]]):
        return "wrong"
    return "right" if told else "silent on coverage"


@functools.cache
def gold_masks():
    """(the identifier types Gold masks, what it shows in their place)."""
    from bezalel.gold import views
    from bezalel.mdm import identifier_types
    from bezalel.rules import files

    config = files.combined(views.CONFIG)
    return [identifier_types.TYPES[name] for name in config.get("masked_identifiers", [])], config["mask"]


def masked(value):
    """The value, at any depth, with the mask in place of each identifier Gold masks, alone or inside a longer one (an ISIN holds a CUSIP).
    A number in words that passes the identifier's check digit is masked too: hiding one too many is the safe side."""
    if isinstance(value, dict):
        return {masked(name): masked(held) for name, held in value.items()}
    if isinstance(value, list):
        return [masked(held) for held in value]
    if not isinstance(value, str):
        return value
    kinds, mask = gold_masks()

    def hidden(token):
        return any(kind.refusal(part) == (part.upper(), None) for kind in kinds for part in (token, token[2:-1]) if len(part) == kind.length)

    return re.sub(r"(?<![$€£A-Za-z0-9])(?<!\d[.,])[A-Za-z0-9*@#]+", lambda found: mask if hidden(found[0]) else found[0], value)


def shown(answer):
    """An answer to read: its words, its query and its rows, with no identifier users may not see."""
    if not answer["sql"]:
        return f"Not answered: AutoOntology wrote no query. Its log says whether its model failed (a 429 is a usage limit).\n{masked(answer['text'])}"
    rows = "\n".join(json.dumps(row, ensure_ascii=False, default=str) for row in masked(answer["rows"]))
    return f"{masked(answer['text'])}\n\nQuery:\n{masked(answer['sql'])}\n\nRows ({len(answer['rows'])}):\n{rows}"


def asked_of(site, question):
    return answer_of(site.call("POST", "/api/chat/completions", {"question": question}, timeout=500))


def declared_questions(path):
    from bezalel.rules import files

    return files.combined(path)["ontology_questions"]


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
        answer = asked_of(site, asked)
    except (refused, ValueError, http.client.HTTPException) as error:
        answer, result["error"] = None, type(error).__name__
    return result | {"verdict": verdict(question, wanted, answer), "seconds": round(time.monotonic() - began), "asked": asked, "expected": wanted, "answer": answer}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=os.environ.get("AUTO_ONTOLOGY_URL"), help="AutoOntology's web address (AUTO_ONTOLOGY_URL)")
    doing = parser.add_mutually_exclusive_group(required=True)
    doing.add_argument("--ask", action="append", metavar="QUESTION", help="Ask this question and print the answer; repeat it for more")
    doing.add_argument("--out", type=Path, help="Grade the declared questions; a private folder for the answers")
    parser.add_argument("--only", default="", help="Ask only the questions that hold these words")
    parser.add_argument("--at-once", type=int, default=3, help="Questions asked at the same time")
    args = parser.parse_args(argv)
    feed = site_client()
    if not args.url:
        sys.exit("Set AUTO_ONTOLOGY_URL first")
    if not feed.TOKEN.exists():
        sys.exit("No token: run `catalog-feed-apply.py token` in your own terminal first")
    site = feed.Site(args.url, feed.TOKEN.read_text().strip())
    return answers(site, feed.Refused, args) if args.ask else grades(site, feed, args)


def answers(site, refused, args):
    def one(question):
        """(whether it was answered, what to read)."""
        try:
            answer = asked_of(site, question)
        except refused as error:  # its message holds no address
            return False, f"Not answered: no answer came ({error})"
        except (ValueError, http.client.HTTPException) as error:
            return False, f"Not answered: no answer came ({type(error).__name__})"
        return (bool(answer["sql"]), shown(answer)) if answer else (False, "Not answered: no answer came")

    with concurrent.futures.ThreadPoolExecutor(args.at_once) as pool:
        given = list(pool.map(one, args.ask))
    for question, (_, said) in zip(args.ask, given):
        print(f"## {question}\n{said}\n")
    return 0 if all(answered for answered, _ in given) else 1


def grades(site, feed, args):
    from bezalel.database_connections import configured, store_engine, url_variable
    from bezalel.rules import files

    if not configured("silver"):
        sys.exit(f"Set {url_variable('silver')} first")
    questions = [each for each in declared_questions(files.ROOT.parent / "destination/ontology/questions.yaml") if args.only.casefold() in each["question"].casefold()]
    if not questions:
        sys.exit("No declared question holds those words")
    try:
        engine = store_engine("silver")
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
