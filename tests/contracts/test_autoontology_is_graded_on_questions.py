"""AutoOntology's answer is graded against the rows the store gives for the same question."""
import importlib.util
import json
from pathlib import Path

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
    ([("0.39079",)], [{"n": 0.3908}], "right"),  # rounded
    ([(None,)], [{"n": 5}], "wrong"),
    ([], [], "right"),
    ([], [{"n": 5}], "wrong"),
])
def test_an_answer_is_right_when_each_expected_row_is_one_of_its_own(expected, rows, verdict):
    assert asking.verdict({"sql": "..."}, expected, asking.answer_of(answered(rows))) == verdict


FALLBACK = "I couldn't write a query that answers this question from the data I could find."


def test_a_question_the_store_cannot_answer_is_right_only_when_it_declines_and_says_why():
    declines = {"declines": True, "says": ["forecast"]}
    assert asking.verdict(declines, None, asking.answer_of(answered(None, sql="", text="That needs a forecast; the data holds none."))) == "right"
    assert asking.verdict(declines, None, asking.answer_of(answered(None, sql="", text=FALLBACK))) == "no answer"
    assert asking.verdict(declines, None, asking.answer_of(answered([{"price": 5}]))) == "wrong"


@pytest.mark.parametrize("rows", [[], [{"total": None}]])
def test_a_decline_may_run_a_query_that_gives_no_value(rows):
    declines = {"declines": True, "says": ["forecast"]}
    assert asking.verdict(declines, None, asking.answer_of(answered(rows, text="There is no forecast for that year."))) == "right"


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
