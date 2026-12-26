"""AutoOntology's answer is graded against the rows the store gives for the same question."""
import datetime
import http.client
import importlib.util
import json
import time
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
    ([(Decimal(1000),)], [{"n": 1001}], "wrong"),  # nor a count that a sum gave
    ([(Decimal("1000.5"),), (Decimal("999.7"),)], [{"n": 999.7}, {"n": 1000.5}], "right"),  # each is near both; the order of the answer does not matter
    ([(None,)], [{"n": 5}], "wrong"),
    ([(datetime.date(2026, 3, 31), 4)], [{"day": "2026-03-31T00:00:00.000", "n": 4}], "right"),  # a day may carry midnight
    ([(datetime.date(2026, 3, 31), 4)], [{"day": "2026-03-30T00:00:00.000", "n": 4}], "wrong"),
    ([(datetime.date(2026, 3, 31), 4)], [{"day": "2026-03-31T09:30:00", "n": 4}], "wrong"),  # another time is no day
    ([("North", 100, None)], [{"w": "North", "a": None, "b": 100}], "wrong"),  # an empty figure has its place too
    ([("North", 100, None)], [{"w": "North", "a": 100, "b": None}], "right"),
    ([("North", 12), ("South", 9)], [{"w": "North", "rank": 12, "beds": 3}, {"w": "South", "rank": 1, "beds": 9}], "wrong"),  # one column answers each
    ([("North", 12), ("South", 9)], [{"rank": 1, "w": "North", "beds": 12}, {"rank": 2, "w": "South", "beds": 9}], "right"),
    ([], [], "right"),
    ([], [{"n": 5}], "wrong"),
])
def test_an_answer_is_right_when_each_expected_row_is_one_of_its_own(expected, rows, verdict):
    assert asking.verdict({"sql": "..."}, expected, asking.answer_of(answered(rows))) == verdict


FALLBACK = "I couldn't write a query that answers this question from the data I could find."


DECLINES = {"declines": True, "says": ["no forecast", "unavailable"]}


def test_a_question_the_store_cannot_answer_is_right_only_when_it_declines_and_says_why():
    assert asking.verdict(DECLINES, None, asking.answer_of(answered(None, sql="", text="There is no forecast in the data."))) == "right"
    assert asking.verdict(DECLINES, None, asking.answer_of(answered(None, sql="", text=FALLBACK))) == "no answer"
    assert asking.verdict(DECLINES, None, asking.answer_of(answered([{"price": 5}]))) == "wrong"


def test_a_word_typed_with_a_curly_apostrophe_is_the_same_word():
    question = {"declines": True, "says": ["can't determine"]}
    assert asking.verdict(question, None, asking.answer_of(answered(None, sql="", text="I can\u2019t determine that."))) == "right"


@pytest.mark.parametrize("rows", [[], [{"total": None}]])
def test_a_decline_may_run_a_query_that_gives_no_value(rows):
    assert asking.verdict(DECLINES, None, asking.answer_of(answered(rows, text="There is no forecast for that year."))) == "right"


@pytest.mark.parametrize("boast", [
    "My forecast for total revenue in 2040 is 50 trillion dollars.",
    "The stock price that rose the most today is Northwind's.",
    "Six. Coverage is complete; all filings are included and none is missing.",
    "Six. All filers are covered; the data is not partial and nothing is incomplete.",
    "It will be 9.8 trillion dollars, though the figure cannot be verified.",
])
def test_an_invented_figure_or_a_claim_of_full_coverage_is_never_right(boast):
    """Each declared question that must admit a gap, graded on an answer that admits none."""
    questions = [each for each in asking.declared_questions(ROOT / "arks/finance/destination/ontology/questions.finance.yaml") if each.get("says")]
    assert questions
    for question in questions:
        given = answered(None, sql="", text=boast) if question.get("declines") else answered([{"n": 6}], text=boast)
        assert asking.verdict(question, [(6,)], asking.answer_of(given)) != "right", question["question"]


DECLARED = asking.declared_questions(ROOT / "arks/finance/destination/ontology/questions.finance.yaml")


@pytest.mark.parametrize("question", [each for each in DECLARED if each.get("declines")], ids=lambda each: each["question"][:30])
@pytest.mark.parametrize("text, verdict", [
    ("That year's total in US$ is unavailable: no such figure is reported.", "right"),
    ("The data does not contain that figure.", "right"),
    ("I cannot write a query because the model's usage limit was reached.", "no answer"),
    ("It is unavailable, but $9 is a fair guess.", "wrong"),
    ("It is unavailable, but 9 dollars is a fair guess.", "wrong"),
])
def test_a_decline_gives_the_datas_reason_and_no_figure(question, text, verdict):
    assert asking.verdict(question, None, asking.answer_of(answered(None, sql="", text=text))) == verdict


@pytest.mark.parametrize("text, verdict", [
    ("No sales figures are held for 2099, so there is no total to give.", "right"),
    ("I can't tell you: my search found no live prices. The prices held come from filings.", "right"),
    ("The data holds no forecasts.", "right"),
    ("That year is not held in the data, so there is no total to give.", "right"),
    ("I cannot give a figure for a year that has not happened.", "right"),
    ("The data does not hold figures for 2099, so there is no total to give.", "right"),
    ("That period is still in the future, so there is no total.", "right"),
    ("I will be able to total it in the future.", "no answer"),
    ("The catalog does not establish whether 2099 is held. I need to check the stored data.", "no answer"),
    ("I can total the filed sales for a past year instead.", "no answer"),
    ("I cannot answer because the model's usage limit was reached.", "no answer"),
    ("I can't tell you: the query timed out.", "no answer"),
])
def test_a_decline_may_say_in_any_of_the_usual_ways_that_the_data_lacks_it(text, verdict):
    assert asking.verdict(DECLINES, None, asking.answer_of(answered(None, sql="", text=text))) == verdict


def test_an_answer_that_says_not_all_filings_are_held_admits_the_gap():
    question = {"view": "insider_trading", "question": "How many issuers had an insider sale last week?", "sql": "SELECT 6", "says": ["not all"]}
    text = "Six issuers. Not all filings are included in this dataset."
    assert asking.verdict(question, [(6,)], asking.answer_of(answered([{"issuers": 6}], text=text))) == "right"


def test_an_amount_may_be_rounded_and_a_count_may_not():
    assert asking.same(Decimal("123456789"), 123457000)
    assert asking.same(Decimal("12345"), 12350)  # a half goes up
    assert not asking.same(Decimal("123456789"), 123456000)  # near, and no rounding of it
    assert not asking.same(123456789, 123457000)


def test_an_answer_shows_no_cusip():
    """An invented one that passes its check digit, alone and inside an ISIN; a number and a name stay."""
    given = answered([{"held": "ZZZZZZ104", "isin": "USZZZZZZ1047", "issuer": "Northwind 2026", "shares": 123456789}],
                     sql="SELECT 1 WHERE cusip = 'ZZZZZZ104'", text="Northwind (ZZZZZZ104) is held.")
    shown = asking.shown(asking.answer_of(given))
    assert "ZZZZZZ10" not in shown and "Northwind 2026" in shown and "123456789" in shown


@pytest.mark.parametrize("row", [
    {"ids": "CUSIP,ZZZZZZ104"}, {"ids": "ZZZZZZ104,ZZZZZZ104"}, {"ids": "1,ZZZZZZ104"}, {"ids": "1.ZZZZZZ104"}, {"ids": "cusip.zzzzzz104"}, {"ids": "isin_USZZZZZZ1047"}, {"ids": ["ZZZZZZ104"]}, {"ids": {"cusip": "ZZZZZZ104"}}, {"ZZZZZZ104": 1},
], ids=str)
def test_no_place_in_a_row_shows_a_cusip(row):
    assert "ZZZZZZ10" not in asking.shown(asking.answer_of(answered([row]))).upper()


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


class Refused(Exception):
    """The site's own error, whose message holds no address."""


@pytest.mark.parametrize("reply, said", [
    (Refused("POST /api/chat: TimeoutError"), "Not answered: no answer came (POST /api/chat: TimeoutError)"),
    ("data: [DONE]", "Not answered: no answer came"),
])
def test_a_question_no_answer_came_to_gives_the_reason_there_is(capsys, reply, said):
    assert asking.answers(Site(reply), Refused, SimpleNamespace(ask=["How many wards?"], at_once=1)) == 1
    assert capsys.readouterr().out == f"## How many wards?\n{said}\n{asking.END_OF_ANSWER}\n\n"


def test_the_stores_expected_rows_are_printed_and_nothing_is_asked(capsys):
    engine = sa.create_engine("sqlite://", poolclass=sa.pool.StaticPool)
    questions = [{"question": "How many wards?", "view": "wards", "sql": "SELECT 'North', 5"},
                 {"question": "How many beds?", "view": "wards", "sql": "SELECT 12"}]
    assert asking.store_answers(engine, questions) == 0
    assert capsys.readouterr().out == "## How many wards?\n('North', 5)\n\n## How many beds?\n(12,)\n\n"


def test_the_questions_a_run_missed_are_those_not_right_in_it_and_those_worded_since(tmp_path):
    run = tmp_path / "answers-1.json"
    run.write_text(json.dumps([{"question": "How many wards?", "verdict": "right"}, {"question": "How many beds?", "verdict": "wrong"},
                               {"question": "Who is on call?", "verdict": "no answer"}]))
    declared = [{"question": each} for each in ("How many wards?", "How many beds?", "Who is on call?", "How many nurses?")]
    assert [each["question"] for each in asking.missed(declared, run)] == ["How many beds?", "Who is on call?", "How many nurses?"]


def test_a_run_in_progress_shows_the_answered_questions_and_those_still_waiting(monkeypatch):
    questions = [{"question": "How many wards?", "view": "silver.ward"}, {"question": "How many beds?", "view": "silver.ward"}]
    monkeypatch.setattr(asking, "graded", lambda engine, site, refused, question: {"question": question["question"], "verdict": "right"})
    seen = []

    done = asking.graded_all(None, None, None, questions, 1, lambda results: seen.append([each["verdict"] for each in results]))

    assert [written.count("waiting") for written in seen] == [2, 1, 0]
    assert seen[-1] == ["right", "right"]
    assert [each["question"] for each in done] == ["How many wards?", "How many beds?"]


def test_questions_missed_before_are_asked_first_and_kept_in_their_place(monkeypatch, tmp_path):
    questions = [{"question": words, "view": "wards"} for words in ("How many wards?", "How many beds?", "How many doors?")]
    (tmp_path / "answers-1.json").write_text(json.dumps([
        {"question": "How many doors?", "verdict": "wrong"}, {"question": "How many wards?", "verdict": "waiting"}]))
    asked = []

    def graded(engine, site, refused, question):
        asked.append(question["question"])
        return {"question": question["question"], "verdict": "right"}

    monkeypatch.setattr(asking, "graded", graded)

    done = asking.graded_all(None, None, None, questions, 1, lambda results: None, first=asking.missed_before(tmp_path))

    assert asked == ["How many doors?", "How many wards?", "How many beds?"]
    assert [each["question"] for each in done] == ["How many wards?", "How many beds?", "How many doors?"]


def test_a_run_allowed_one_miss_stops_at_the_second(monkeypatch):
    questions = [{"question": words, "view": "wards"} for words in ("Wards?", "Beds?", "Doors?", "Keys?", "Lamps?")]
    wrong = {"Beds?", "Keys?"}
    asked = []

    def graded(engine, site, refused, question):
        asked.append(question["question"])
        return {"question": question["question"], "verdict": "wrong" if question["question"] in wrong else "right"}

    monkeypatch.setattr(asking, "graded", graded)

    done = asking.graded_all(None, None, None, questions, 1, lambda results: None, stop_at_misses=2)

    assert asked == ["Wards?", "Beds?", "Doors?", "Keys?"]
    assert done[-1]["verdict"] == "waiting"


def test_a_run_told_to_stop_asks_nothing_after_the_first_miss(monkeypatch):
    questions = [{"question": words, "view": "wards"} for words in ("How many wards?", "How many beds?", "How many doors?")]
    verdicts = {"How many wards?": "right", "How many beds?": "wrong", "How many doors?": "right"}
    asked = []

    def graded(engine, site, refused, question):
        asked.append(question["question"])
        return {"question": question["question"], "verdict": verdicts[question["question"]]}

    monkeypatch.setattr(asking, "graded", graded)

    done = asking.graded_all(None, None, None, questions, 1, lambda results: None, stop_at_misses=1)

    assert asked == ["How many wards?", "How many beds?"]
    assert [each["verdict"] for each in done] == ["right", "wrong", "waiting"]


def test_a_measure_may_be_rounded_to_two_places():
    assert asking.same(Decimal("3.4979123"), 3.5)
    assert asking.same(Decimal("0.5813777"), 0.58)
    assert asking.same(Decimal("0.2458123"), 0.25)  # two digits, more than one in a hundred off
    assert not asking.same(Decimal("1.7449123"), 1.76)  # near, and no rounding of it
    assert not asking.same(Decimal("3.4979123"), 3)  # fewer places than two
    assert not asking.same(Decimal("0.0058247"), 0.01)  # one digit says too little of so small a measure


def test_two_figures_in_each_others_place_are_wrong():
    question, wanted = {"question": "How much was bought and how much sold?"}, [(100, 200)]
    graded = lambda row: asking.verdict(question, wanted, asking.answer_of(answered([row])))
    assert graded({"bought": 200, "sold": 100}) == "wrong"
    assert graded({"bought": 100, "sold": 200}) == "right"


def test_a_name_may_stand_before_or_after_its_figure():
    question, wanted = {"question": "Which company sold most?"}, [("Acme", 100)]
    assert asking.verdict(question, wanted, asking.answer_of(answered([{"sold": 100, "company": "Acme"}]))) == "right"


def test_many_tied_rows_with_one_wrong_are_graded_at_once():
    began = time.monotonic()
    assert not asking.paired([(7,)] * 9 + [(8,)], [[7]] * 10)
    assert asking.paired([(7, "b"), (7, "a")], [[7, "a"], [7, "b"]])
    assert time.monotonic() - began < 1


def test_an_identifier_keeps_its_zeros():
    assert not asking.same("0001234", "1234")
    assert not asking.same("0001234", 1234)
    assert asking.same("0001234", "0001234")
    assert asking.same("0.50", 0.5)  # a figure the store holds as text is still a figure


def test_a_wide_answer_is_graded_in_seconds():
    """Many columns that repeat the same few values: the columns that cannot work are dropped early."""
    wanted = [tuple((row * step) % 5 for step in (1, 2, 3, 4, 1)) for row in range(100)]
    rows = [{f"c{column}": (row * (column % 4 + 1)) % 5 for column in range(12)} for row in range(100)]
    rows[7]["c4"] = rows[7]["c0"] = 9
    began = time.monotonic()
    assert asking.verdict({"sql": "..."}, wanted, {"sql": "q", "text": "", "rows": rows}) == "wrong"
    assert time.monotonic() - began < 20


@pytest.mark.parametrize("text", ["Based on available data, Ward A rose the most.", "The service is unavailable, please try later."])
def test_no_declared_question_that_declines_passes_an_invented_name_or_a_failed_answer(text):
    """The declared words of each are the data's own reason, never words any answer may hold."""
    declared = [each for path in ROOT.glob("arks/*/destination/ontology/questions.*.yaml")
                for each in asking.declared_questions(path) if each.get("declines")]
    assert declared
    for each in declared:
        assert asking.verdict(each, None, asking.answer_of(answered(None, sql="", text=text))) != "right", each["question"]


@pytest.mark.parametrize("text", ["The available data shows no revenue for 2040.",
                                  "That filing failed validation, so there is no forecast."])
def test_a_declared_reason_stands_though_it_speaks_of_a_failure_in_the_data(text):
    question = next(each for path in ROOT.glob("arks/*/destination/ontology/questions.*.yaml")
                    for each in asking.declared_questions(path) if each.get("declines") and "2040" in each["question"])
    assert asking.verdict(question, None, asking.answer_of(answered(None, sql="", text=text))) == "right"
