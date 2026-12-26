#!/usr/bin/env python3
"""Ask AutoOntology a question, or grade it on the declared ones.

Run from a checkout, in its environment, with AUTO_ONTOLOGY_URL set (or --url):
  PYTHONPATH=. uv run python <this file> --ask "<question>" [--ask "<question>" ...]    prints each answer, its query and its rows
  PYTHONPATH=. uv run python <this file> --out <a private folder> [--only <words>]      asks the declared questions and grades each
  PYTHONPATH=. uv run python <this file> --out <a private folder> --probe [--start N] [--limit N] [--skip <words>] [--joins]
                                                                    asks data quality questions made from the stores' tables and grades each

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
import itertools
import json
import os
import re
import sys
import threading
import time
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import sqlalchemy as sa

SKILLS = Path(__file__).resolve().parents[2]
CLOSE = Decimal("0.001")  # an answer may round
MIDNIGHT = re.compile(r"[T ]00:00:00(?:\.0+)?(?:Z|\+00:00)?$")
DENIED = re.compile(r"\b(?:not|no|nothing|never|none)(?: is| are| a)? $", re.IGNORECASE)
# how any answer says the data lacks what was asked, whatever words its question lists
LACKS = re.compile(r"\bno\b[^.]{0,60}\b(?:are|is) held\b|\b(?:is|are) not held\b|\bfound no\b|\bholds? no\b|\bdo(?:es)? not hold\b|\bis (?:still )?in the future\b|\bcan(?:'t|not) (?:tell|give|say|answer|determine)\b", re.IGNORECASE)
# words of a reply about the model or the query, not about the data: never a reason the data gives
BROKE = re.compile(r"usage limit|rate limit|timed out|time(?:d)? ?out|\bfailed\b|\b429\b", re.IGNORECASE)
# The service itself failed, whatever reason the text goes on to give
DOWN = re.compile(r"service (?:is )?(?:temporarily )?unavailable|try (?:again )?later|usage limit|rate limit|\b429\b", re.IGNORECASE)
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
    """Whether the answer's value is the store's: a count is exact, a whole amount may be rounded, a measure is within CLOSE,
    a day may carry midnight."""
    if one is None or other is None:
        return one is other
    if isinstance(one, date):
        return MIDNIGHT.sub("", str(other).strip()) == MIDNIGHT.sub("", str(one))
    if isinstance(one, str) and re.match(r"0\d", one):  # an identifier: its zeros are part of it
        return str(other).strip() == one
    try:
        left, right = Decimal(str(one)), Decimal(str(other))
        if isinstance(one, int):
            return left == right
        if left == left.to_integral_value():
            return rounded(left, right)
        off = abs(left - right) / abs(left)
        return off <= CLOSE or (len(right.normalize().as_tuple().digits) >= 2 and right == left.quantize(Decimal(1).scaleb(min(right.as_tuple().exponent, -2)), ROUND_HALF_UP))
    except InvalidOperation:
        return str(one).strip().casefold() == str(other).strip().casefold()


def figure(value):
    return isinstance(value, (int, float, Decimal)) or (isinstance(value, str) and re.fullmatch(r"-?\d+(\.\d+)?(E[+-]?\d+)?", value) is not None)


def columns_of(wanted, rows):
    """For each way the answer's columns can stand for the store's, the same for every row, which rows hold which: figures in
    the store's order and names in the store's order, an empty figure in its place; an answer may hold more, and may set a
    name before or after its figures. A choice no rows can fill is dropped before another column is added to it."""
    places, wide = range(len(wanted[0])), range(min(len(row) for row in rows))
    holds = [[[[same(each[place], row[at]) for row in rows] for each in wanted] for at in wide] for place in places]
    numeric = [all(each[place] is None or figure(each[place]) for each in wanted) for place in places]

    def chosen(taken, so_far):
        place = len(taken)
        if place == len(wanted[0]):
            yield so_far
            return
        after = max((at for one, at in enumerate(taken) if numeric[one] is numeric[place]), default=-1)
        for at in wide[after + 1:]:
            if at not in taken:
                both = [[was and now for was, now in zip(left, right)] for left, right in zip(so_far, holds[place][at])]
                if matched(both):
                    yield from chosen((*taken, at), both)

    yield from chosen((), [[True] * len(rows) for _ in wanted])


def matched(holds):
    """Whether each wanted row has a row of its own, in any order. A wanted row that finds its rows taken moves their holders to
    other rows, so many alike rows cost no more than a few."""
    taker = {}

    def place(one, seen):
        for at in range(len(holds)):
            if holds[one][at] and at not in seen:
                seen.add(at)
                if at not in taker or place(taker[at], seen):
                    taker[at] = one
                    return True
        return False

    return all(place(one, set()) for one in range(len(holds)))


def paired(wanted, rows):
    """Whether each wanted row has a row of its own among as many rows, read from the same columns throughout."""
    if len(wanted) != len(rows):
        return False
    if not wanted:
        return True
    return next(columns_of(wanted, rows), None) is not None


def admits(text, says):
    """Whether the text holds one of these words, not denied: "not partial" admits nothing."""
    text = text.replace("\u2019", "'")  # a model types either apostrophe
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
        gave_reason = not DOWN.search(answer["text"]) and (told or (LACKS.search(answer["text"]) and not BROKE.search(answer["text"])))
        return "wrong" if valued else "right" if gave_reason else "no answer"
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

    return re.sub(r"(?<![$€£A-Za-z0-9])(?!(?<=\d\.)\d+(?![A-Za-z0-9*@#]))[A-Za-z0-9*@#]+", lambda found: mask if hidden(found[0]) else found[0], value)


END_OF_ANSWER = "[end of answer]"  # closes each printed answer, so the chat hook shows the answer and nothing else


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


def missed(questions, run):
    """The questions a saved run did not get right: a question worded since is one of them."""
    right = {each["question"] for each in json.loads(run.read_text()) if each["verdict"] == "right"}
    return [each for each in questions if each["question"] not in right]


def expected(engine, question):
    """(the question with its subject, the rows the store gives). `pick` finds the subject, so no name is declared."""
    with engine.connect() as store:
        subject = dict(store.execute(sa.text(question["pick"])).mappings().one()) if question.get("pick") else {}
        rows = [tuple(row) for row in store.execute(sa.text(question["sql"]), subject)] if question.get("sql") else None
    return question["question"].format(**subject), rows


COUNTABLE = (str, int, float, Decimal, date, datetime, bool)


def countable(kind):
    """Whether a column's values can be counted apart: a document or an array cannot."""
    try:
        return kind.python_type in COUNTABLE
    except NotImplementedError:
        return False


def text_columns(held, store, table):
    """The table's text columns: in one, empty text is empty as much as no value is."""
    return {column["name"] for column in held.get_columns(table, schema=store) if isinstance(column["type"], sa.String)}


def orphans(quote, child, parent, pairs, text):
    """(question, SQL) for the child rows whose filled join columns match no parent row. `child` and `parent` are (store, table),
    `pairs` the (child column, parent column) of the join, `text` the child's text columns."""
    (store, table), (held, name) = child, parent
    filled = " AND ".join(f"c.{quote(mine)} IS NOT NULL" + (f" AND c.{quote(mine)} <> ''" if mine in text else "")
                          for mine, _ in pairs)
    found = " AND ".join(f"p.{quote(theirs)} = c.{quote(mine)}" for mine, theirs in pairs)
    columns = ", ".join(f'the column "{mine}"' for mine, _ in pairs)
    return (f"How many rows of the {table.replace('_', ' ')} table in {store} have a value in {columns} that matches "
            f"no row of the {name.replace('_', ' ')} table in {held}?",
            f"SELECT COUNT(*) FROM {quote(store)}.{quote(table)} c WHERE {filled} AND NOT EXISTS "
            f"(SELECT 1 FROM {quote(held)}.{quote(name)} p WHERE {found})")


def join_probes(engine, joins):
    """Data model questions: each join ((store, child), (store, parent), column) asked from both sides, a child with no parent and a
    parent with no child."""
    held, quote = sa.inspect(engine), engine.dialect.identifier_preparer.quote
    made = []
    for (store, child), (above, parent), column in joins:
        lone, sql = orphans(quote, (store, child), (above, parent), [(column, column)], text_columns(held, store, child))
        childless = (f"How many rows of the {parent.replace('_', ' ')} table in {above} have no row in the {child.replace('_', ' ')} "
                     f'table in {store} with the same value in the column "{column}"?')
        missing = (f"SELECT COUNT(*) FROM {quote(above)}.{quote(parent)} p WHERE NOT EXISTS "
                   f"(SELECT 1 FROM {quote(store)}.{quote(child)} c WHERE c.{quote(column)} = p.{quote(column)})")
        made += [{"kind": "no parent", "view": f"{store}.{child}", "question": lone, "sql": sql},
                 {"kind": "no child", "view": f"{above}.{parent}", "question": childless, "sql": missing}]
    return made


def model_joins(engine, store="silver"):
    """The semantic model's joins the data bears out, as the semantic-views skill declares and measures them."""
    from bezalel.rules import files, inventory

    path = SKILLS / "semantic-views/scripts/semantic_views.py"
    spec = importlib.util.spec_from_file_location("semantic_views", path)
    views = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(views)
    model = views.declared(files.ROOT.parent / "destination/ontology/semantic-views.yaml")
    pairs = views.declared_joins(inventory.build()["datasets"], model["semantic_joins"])
    return [(child, parent, found[0]) for (child, parent), found in views.measured_joins(engine, store, pairs) if found[0]]


def probes(engine, stores, skip=()):
    """Data quality questions made from the names of the stores' tables, columns and foreign keys, each with the SQL whose rows answer
    it: a table's rows, the rows a foreign key finds no parent for, and each column's empty rows and different values. Made at run
    time, never written down. Taken a table at a time, in turn, so the first questions cover every table."""
    held = sa.inspect(engine)
    quote = engine.dialect.identifier_preparer.quote
    every = []
    for store in stores:
        for table in sorted(held.get_table_names(schema=store) + held.get_view_names(schema=store)):
            if any(word in f"{store}.{table}" for word in skip):
                continue
            named, words = f"{quote(store)}.{quote(table)}", f"the {table.replace('_', ' ')} table in {store}"
            asks = [("rows", f"How many rows does {words} hold?", f"SELECT COUNT(*) FROM {named}")]
            for key in held.get_foreign_keys(table, schema=store):
                pairs = list(zip(key["constrained_columns"], key["referred_columns"]))
                asks.append(("no parent", *orphans(quote, (store, table), (key["referred_schema"] or store, key["referred_table"]),
                                                   pairs, text_columns(held, store, table))))
            for column in held.get_columns(table, schema=store):
                if countable(column["type"]):
                    name, said = quote(column["name"]), f'the column "{column["name"]}"'  # a column named row is not "no row"
                    # a text column also says "none" with empty text
                    blank = f" OR {name} = ''" if isinstance(column["type"], sa.String) else ""
                    asks.append(("empty", f"In how many rows of {words} is {said} empty?", f"SELECT COUNT(*) FROM {named} WHERE {name} IS NULL{blank}"))
                    asks.append(("different", f"How many different values does {said} of {words} hold?", f"SELECT COUNT(DISTINCT {name}) FROM {named}"))
            every.append([{"kind": kind, "view": f"{store}.{table}", "question": asked, "sql": sql} for kind, asked, sql in asks])
    return [each for turn in itertools.zip_longest(*every) for each in turn if each]


def timed(engine, sql):
    """The seconds the store takes to run the answer's query as the reader, or why it did not."""
    began = time.monotonic()
    try:
        with engine.connect() as store:
            store.execute(sa.text(re.sub(r"(?<![:\w\\]):(?=\w)", r"\\:", sql))).fetchall()  # a colon in the query is not a parameter
    except sa.exc.SQLAlchemyError as error:  # its message can hold the address
        return f"failed ({type(error).__name__})"
    return round(time.monotonic() - began, 3)


def graded(engine, site, refused, question):
    began = time.monotonic()
    result = {"question": question["question"], "view": question["view"], "kind": question.get("kind")}
    try:
        asked, wanted = expected(engine, question)
    except sa.exc.SQLAlchemyError as error:  # its message can hold the address
        return result | {"verdict": f"not measured ({type(error).__name__})"}
    try:
        answer = asked_of(site, asked)
    except (refused, ValueError, http.client.HTTPException) as error:
        answer, result["error"] = None, type(error).__name__
    found = verdict(question, wanted, answer)
    if found == "wrong" and question.get("sql"):  # a store a load is writing moves: read it again once
        try:
            asked, wanted = expected(engine, question)
            found = verdict(question, wanted, answer)
        except sa.exc.SQLAlchemyError as error:
            result["error"] = type(error).__name__
    if answer and answer["sql"]:
        result["query_seconds"] = timed(engine, answer["sql"])
    return result | {"verdict": found, "seconds": round(time.monotonic() - began), "asked": asked,
                     "expected": wanted, "answer": answer}


def missed_before(folder):
    """The questions any saved run in the folder did not get right: the ones a change is most likely to have missed."""
    return {each["question"] for saved in Path(folder).glob("answers-*.json") for each in json.loads(saved.read_text())
            if each["verdict"] not in ("right", "waiting")}


def graded_all(engine, site, refused, questions, at_once, wrote, stop_at_misses=0, first=frozenset()):
    """Each question graded, those in `first` asked before the rest, the results in the order given. `wrote` gets the results at the start and after each answer, the unanswered ones waiting.
    With `stop_at_misses`, no question is asked once that many answers are not right; those left stay waiting."""
    results = [{"question": each["question"], "view": each["view"], "kind": each.get("kind"), "verdict": "waiting"} for each in questions]
    wrote(results)
    misses, enough = [], threading.Event()

    def ask(place):
        if enough.is_set():
            return results[place]
        result = graded(engine, site, refused, questions[place])
        if stop_at_misses and result["verdict"] != "right":
            misses.append(place)
            if len(misses) >= stop_at_misses:
                enough.set()
        return result

    with concurrent.futures.ThreadPoolExecutor(at_once) as pool:
        order = sorted(range(len(questions)), key=lambda place: questions[place]["question"] not in first)
        asked = {pool.submit(ask, place): place for place in order}
        for done in concurrent.futures.as_completed(asked):
            results[asked[done]] = done.result()
            wrote(results)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=os.environ.get("AUTO_ONTOLOGY_URL"), help="AutoOntology's web address (AUTO_ONTOLOGY_URL)")
    doing = parser.add_mutually_exclusive_group(required=True)
    doing.add_argument("--ask", action="append", metavar="QUESTION", help="Ask this question and print the answer; repeat it for more")
    doing.add_argument("--expected", action="store_true", help="Print the store's rows for the declared questions; ask nothing")
    doing.add_argument("--out", type=Path, help="Grade the declared questions; a private folder for the answers")
    parser.add_argument("--dashboard", type=Path, metavar="FOLDER", help="With --out: rebuild FOLDER/dashboard.html after each answer (--out is inside it)")
    parser.add_argument("--only", default="", help="Ask only the questions that hold these words")
    parser.add_argument("--missed", type=Path, metavar="RUN", help="Ask only what this saved run of every question did not get right")
    parser.add_argument("--at-once", type=int, default=3, help="Questions asked at the same time")
    parser.add_argument("--stop-at-misses", type=int, default=0, metavar="COUNT",
                        help="With --out: ask first what a saved run missed, and nothing more once COUNT answers are not right")
    parser.add_argument("--probe", action="store_true", help="With --out: ask data quality questions made from the stores' tables")
    parser.add_argument("--joins", action="store_true", help="With --probe: ask about the semantic model's joins instead")
    parser.add_argument("--stores", default="master,reference,silver", help="With --probe: the stores (schemas) AutoOntology reads")
    parser.add_argument("--start", type=int, default=0, help="With --probe: the first question, counted from 0")
    parser.add_argument("--limit", type=int, default=50, help="With --probe: how many questions")
    parser.add_argument("--skip", default="", help="With --probe: leave out tables whose store.table holds one of these words, comma-separated")
    args = parser.parse_args(argv)
    if args.expected:
        return from_the_store(args)
    feed = site_client()
    if not args.url:
        sys.exit("Set AUTO_ONTOLOGY_URL first")
    if not feed.TOKEN.exists():
        sys.exit("No token: run `catalog-feed-apply.py token` in your own terminal first")
    site = feed.Site(args.url, feed.TOKEN.read_text().strip())
    return answers(site, feed.Refused, args) if args.ask else grades(site, feed, args)


def store_answers(engine, questions):
    """Each question with the rows the store gives for it: how a declared query is read before it grades an answer."""
    for each in questions:
        asked, rows = expected(engine, each)
        print(masked("\n".join([f"## {asked}", *(str(row) for row in rows or [])])) + "\n")
    return 0


def from_the_store(args):
    from bezalel.database_connections import configured, store_engine, url_variable
    from bezalel.rules import files

    if not configured("silver"):
        sys.exit(f"Set {url_variable('silver')} first")
    try:
        return store_answers(store_engine("silver"), [each for each in declared_questions(
            files.ROOT.parent / "destination/ontology/questions.yaml") if args.only.casefold() in each["question"].casefold()])
    except Exception as error:  # a driver's message can hold the address
        sys.exit(f"Stopped ({type(error).__name__})")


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
        print(f"## {masked(question)}\n{said}\n{END_OF_ANSWER}\n")
    return 0 if all(answered for answered, _ in given) else 1


def grades(site, feed, args):
    from bezalel.database_connections import configured, store_engine, url_variable
    from bezalel.rules import files

    if not configured("silver"):
        sys.exit(f"Set {url_variable('silver')} first")
    try:
        engine = store_engine("silver")
        if args.probe:
            made = (join_probes(engine, model_joins(engine)) if args.joins else
                    probes(engine, args.stores.split(","), [word for word in args.skip.split(",") if word]))
            questions = made[args.start:args.start + args.limit]
            print(f"questions {args.start} to {args.start + len(questions) - 1} of the {len(made)} made from the stores")
        else:
            questions = [each for each in declared_questions(files.ROOT.parent / "destination/ontology/questions.yaml")
                         if args.only.casefold() in each["question"].casefold()]
            questions = missed(questions, args.missed) if args.missed else questions
        if not questions:
            sys.exit("No question to ask: none holds those words, or the run missed none")
        run = f"probe-{'joins-' if args.joins else ''}{args.start}" if args.probe else "answers"
        saved = args.out / f"{run}-{datetime.now():%Y%m%d%H%M%S}.json"

        def wrote(results):
            feed.private(saved, json.dumps(results, indent=1, default=str))
            if args.dashboard:
                import question_dashboard  # it reads this file's folder, so it is loaded only when asked for

                question_dashboard.write(args.dashboard)

        results = graded_all(engine, site, feed.Refused, questions, args.at_once, wrote, args.stop_at_misses,
                             missed_before(args.out) if args.stop_at_misses else frozenset())
    except Exception as error:  # a driver's message can hold the address
        sys.exit(f"Stopped ({type(error).__name__})")
    for each in results:
        print(f"{each['verdict']:<20} {each.get('seconds', 0):>4} s  {each['view']}: {each['question']}")
    right = sum(each["verdict"] == "right" for each in results)
    print(f"{right} of {len(results)} right")
    if args.probe:
        for kind, of_kind in itertools.groupby(sorted(results, key=lambda each: each["kind"]), key=lambda each: each["kind"]):
            of_kind = list(of_kind)
            print(f"  {kind}: {sum(each['verdict'] == 'right' for each in of_kind)} of {len(of_kind)} right")
    if any(each["verdict"] == "no answer" for each in results):
        print("A question with no answer is not graded: AutoOntology's log says whether its model failed (a 429 is a usage limit)")
    return 0 if right == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
