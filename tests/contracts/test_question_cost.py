"""A question's cost is the gateway attempts only its window holds; an attempt two windows hold is shared, never split. Invented values only."""
import importlib
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "skills/model-gateway/scripts"))
question_cost = importlib.import_module("question_cost")
gateway = importlib.import_module("gateway")

T = datetime(2026, 12, 21, 15, 0, tzinfo=timezone.utc)


def line(seconds, trace, tokens=(1000, 100), api_cost="0.000150"):
    return json.dumps({"at": (T + timedelta(seconds=seconds)).isoformat(), "model": "openai/gpt-6-luna", "served_by": "gpt-6-luna",
                       "status": "ok", "tokens_in": tokens[0], "tokens_out": tokens[1], "seconds": 2.0, "cost": "0",
                       "api_cost": api_cost, "context_max": 10000, "trace": trace})


def question(name, start, end):
    return {"id": name, "source": "api", "question": f"How many widgets in {name}?", "asked": T + timedelta(seconds=start),
            "answered": None if end is None else T + timedelta(seconds=end)}


def run(questions, lines, kept_from=T, report_from=T):
    rows, unread = gateway.read_usage(lines)
    report, rest = question_cost.cost(questions, rows, kept_from, report_from)
    return {q["question"].split()[-1].rstrip("?"): q for q in report}, rest, unread


def test_a_question_asked_alone_holds_its_own_calls():
    report, rest, _ = run([question("alpha", 10, 40)], [line(12, "a"), line(20, "b"), line(21, "b"), line(70, "c")])
    alpha = report["alpha"]
    assert (alpha["calls"], alpha["attempts"], alpha["tokens_in"], alpha["tokens_out"]) == (2, 3, 3000, 300)
    assert alpha["api_cost"] == Decimal("0.000450")
    assert (alpha["seconds"], alpha["shared"]) == (30.0, 0)
    assert rest == {"unanswered": 0, "before": 0, "no_call": 0, "outside": 1, "in_several": 0}


def test_an_attempt_two_questions_hold_is_shared_not_split():
    report, rest, _ = run([question("alpha", 10, 40), question("beta", 30, 60)], [line(15, "a"), line(35, "b"), line(50, "c")])
    assert (report["alpha"]["attempts"], report["alpha"]["shared"]) == (1, 1)
    assert (report["beta"]["attempts"], report["beta"]["shared"]) == (1, 1)
    assert rest["in_several"] == 1


def test_an_unanswered_question_still_shares_the_calls_in_its_window():
    report, _, _ = run([question("alpha", 10, None), question("beta", 30, 60)], [line(40, "a"), line(55, "b")])
    assert list(report) == ["beta"]
    assert (report["beta"]["attempts"], report["beta"]["shared"]) == (0, 2)


def test_a_call_is_owned_whole_by_its_trace():
    alone, rest, _ = run([question("alpha", 10, 40)], [line(38, "a"), line(45, "a")])
    assert (alone["alpha"]["calls"], alone["alpha"]["attempts"], rest["outside"]) == (1, 2, 0)
    both, rest, _ = run([question("alpha", 10, 40), question("beta", 42, 70)], [line(38, "a"), line(45, "a")])
    assert (both["alpha"]["attempts"], both["alpha"]["shared"], both["beta"]["attempts"], both["beta"]["shared"]) == (0, 2, 0, 2)
    assert rest["in_several"] == 2


def test_a_question_running_over_the_first_day_holds_its_calls_and_is_not_reported():
    report, rest, _ = run([question("alpha", 10, 100), question("beta", 120, 150)], [line(90, "a"), line(130, "b")],
                          report_from=T + timedelta(seconds=60))
    assert list(report) == ["beta"]
    assert (rest["outside"], rest["in_several"]) == (0, 0)


def test_a_partly_priced_question_has_no_price():
    report, _, _ = run([question("alpha", 10, 40)], [line(12, "a"), line(20, "b", api_cost=None)])
    assert report["alpha"]["api_cost"] is None


def test_a_question_with_no_call_kept_is_counted_not_costed_at_nothing():
    report, rest, _ = run([question("alpha", 10, 40)], [])
    assert report["alpha"]["api_cost"] is None
    assert rest["no_call"] == 1


def test_a_time_with_no_zone_is_refused():
    naive = question("alpha", 10, 40)
    naive["asked"] = naive["asked"].replace(tzinfo=None)
    with pytest.raises(ValueError):
        question_cost.cost([naive], [], T, T)


def test_a_question_before_the_gateway_kept_calls_is_not_costed_at_nothing():
    report, rest, _ = run([question("alpha", 10, 40), question("beta", 100, 130), question("gamma", 150, None)],
                          [line(110, "a")], kept_from=T + timedelta(seconds=90))
    assert list(report) == ["beta"]
    assert (rest["before"], rest["unanswered"]) == (1, 1)


def test_a_model_with_no_api_price_has_none_and_a_cut_line_is_counted():
    report, _, unread = run([question("alpha", 10, 40)], [line(12, "a", api_cost=None), '{"at": "2026-12-21T15:00'])
    assert report["alpha"]["api_cost"] is None
    assert unread == 1
