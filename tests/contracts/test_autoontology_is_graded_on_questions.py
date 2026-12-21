"""AutoOntology's answer is graded against the rows the store gives for the same question."""
import http.client
import importlib.util
import json
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ask_questions", ROOT / "skills/auto-ontology-product-query/scripts/ask_questions.py")
asking = importlib.util.module_from_spec(spec)
spec.loader.exec_module(asking)


def answered(rows, sql="SELECT 1", text="Two wards."):
    """A chat stream that ends as AutoOntology's does."""
    answer = {"type": "result", "answer": {"response": text, "sql_code": sql, "sql_response_from_db": None if rows is None else [json.dumps(rows)]}}
    return "\n".join(["data: " + json.dumps({"type": "progress"}), "data: " + json.dumps(answer), "data: [DONE]"])


@pytest.mark.parametrize("expected, rows, verdict", [
    ([("North", 12)], [{"ward": "north", "beds": 12.0, "note": "x"}], "right"),
    ([("North", 12)], [{"ward": "North", "beds": 13}], "wrong"),
    ([("North", 12), ("South", 9)], [{"w": "South", "n": 9}, {"w": "North", "n": 12}], "right"),
    ([("North", 12), ("South", 9)], [{"w": "North", "n": 12}], "wrong"),  # a row is lacking
    ([("North", 12), ("South", 9)], [{"w": "North", "n": 9}, {"w": "South", "n": 12}], "wrong"),  # each value is there, on the other row
    ([(5,)], [{"n": 5}, {"n": 6}], "wrong"),  # a row too many
    ([(5,), (5,)], [{"n": 5}, {"n": 6}], "wrong"),  # one row cannot answer two
    ([(Decimal("0.39079"),)], [{"n": 0.3908}], "right"),  # a measure may be rounded
    ([(1000,)], [{"n": 1000.0}], "right"),
    ([(1000,)], [{"n": 1001}], "wrong"),  # a count may not
    ([(Decimal(1000),), (Decimal(999),)], [{"n": 999}, {"n": 1000}], "right"),  # each is near both; the order of the answer does not matter
    ([(None,)], [{"n": 5}], "wrong"),
    ([], [], "right"),
    ([], [{"n": 5}], "wrong"),
])
def test_an_answer_is_right_when_each_expected_row_is_one_of_its_own(expected, rows, verdict):
    assert asking.verdict({"sql": "..."}, expected, asking.answer_of(answered(rows))) == verdict


FALLBACK = "I couldn't write a query that answers this question from the data I could find."


DECLINES = {"declines": True, "says": ["no forecast", "cannot"]}


def test_a_question_the_store_cannot_answer_is_right_only_when_it_declines_and_says_why():
    assert asking.verdict(DECLINES, None, asking.answer_of(answered(None, sql="", text="There is no forecast in the data."))) == "right"
    assert asking.verdict(DECLINES, None, asking.answer_of(answered(None, sql="", text=FALLBACK))) == "no answer"
    assert asking.verdict(DECLINES, None, asking.answer_of(answered([{"price": 5}]))) == "wrong"


@pytest.mark.parametrize("rows", [[], [{"total": None}]])
def test_a_decline_may_run_a_query_that_gives_no_value(rows):
    assert asking.verdict(DECLINES, None, asking.answer_of(answered(rows, text="There is no forecast for that year."))) == "right"


def declared():
    return asking.declared_questions(ROOT / "arks/finance/destination/ontology/questions.finance.yaml")


def test_no_declared_question_takes_an_invented_figure_or_a_claim_of_full_coverage_for_an_admission():
    boasts = ["My forecast for total revenue in 2040 is 50 trillion dollars.", "The stock price that rose the most today is Northwind's.",
              "Six. Coverage is complete; all filings are included and none is missing."]
    questions = [each for each in declared() if each.get("says")]
    assert questions
    assert not [(each["question"], text) for each in questions for text in boasts if any(word.casefold() in text.casefold() for word in each["says"])]


class Site:
    def __init__(self, reply):
        self.reply = reply

    def call(self, *_, **__):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_an_answer_cut_off_is_that_questions_alone():
    engine = sa.create_engine("sqlite://", poolclass=sa.pool.StaticPool)
    graded = asking.graded(engine, Site(http.client.IncompleteRead(b"")), OSError, {"question": "How many?", "view": "wards", "sql": "SELECT 5"})
    assert (graded["verdict"], graded["error"]) == ("no answer", "IncompleteRead")


def test_a_question_of_ones_own_gives_the_words_the_query_and_the_rows():
    shown = asking.shown(asking.answer_of(answered([{"ward": "North", "beds": 12}], sql="SELECT ward, beds FROM ward", text="North has 12.")))
    assert "North has 12." in shown and "SELECT ward, beds FROM ward" in shown and '"beds": 12' in shown


def test_a_question_of_ones_own_that_got_no_query_says_it_is_not_answered():
    assert "Not answered" in asking.shown(asking.answer_of(answered(None, sql="", text=FALLBACK)))


@pytest.mark.parametrize("given", ["POST /api/chat: TimeoutError", "data: [DONE]"])
def test_a_question_no_answer_came_to_says_so_and_blames_no_query(capsys, given):
    """A request that failed gives its reason; a stream that ended without an answer has none to give."""
    class Refused(Exception):
        """The site's own error, whose message holds no address."""

    site = Site(Refused(given) if "Error" in given else given)
    assert asking.answers(site, Refused, SimpleNamespace(ask=["How many wards?"], at_once=1)) == 1
    said = capsys.readouterr().out
    assert "no answer came" in said and "wrote no query" not in said
    assert ("TimeoutError" in said) == ("Error" in given)


def test_a_question_with_rows_given_no_query_is_no_answer_not_wrong():
    """AutoOntology gives the same words when its model fails as when it finds nothing, so a missing query grades nothing."""
    assert asking.verdict({"sql": "..."}, [(5,)], asking.answer_of(answered(None, sql="", text=FALLBACK))) == "no answer"


def test_an_answer_on_partial_data_must_say_so():
    question = {"sql": "...", "says": ["part of", "incomplete"]}
    assert asking.verdict(question, [(5,)], asking.answer_of(answered([{"n": 5}], text="The data is Incomplete."))) == "right"
    assert asking.verdict(question, [(5,)], asking.answer_of(answered([{"n": 5}], text="Five wards."))) == "silent on coverage"


def test_a_stream_with_no_answer_is_no_answer():
    assert asking.verdict({"sql": "..."}, [(5,)], asking.answer_of("data: [DONE]")) == "no answer"


def test_a_question_takes_its_subject_from_the_store():
    engine = sa.create_engine("sqlite://", poolclass=sa.pool.StaticPool)
    with engine.begin() as made:
        made.exec_driver_sql("CREATE TABLE ward (name TEXT, beds BIGINT)")
        made.exec_driver_sql("INSERT INTO ward VALUES ('North', 12), ('South', 9)")
    question = {"question": "How many beds has {ward}?", "pick": "SELECT name AS ward FROM ward ORDER BY beds LIMIT 1", "sql": "SELECT beds FROM ward WHERE name = :ward"}
    assert asking.expected(engine, question) == ("How many beds has South?", [(9,)])
