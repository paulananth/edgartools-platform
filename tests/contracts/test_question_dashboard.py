"""The dashboard shows each graded run whole, gives a question the cost of its own run only, and shows no masked identifier. Invented values only."""
import importlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/auto-ontology-product-query/scripts"))
dashboard = importlib.import_module("question_dashboard")

T = datetime(2026, 12, 21, 15, 0, tzinfo=timezone.utc)


def graded(question="How many wards?", seconds=30, text="Two.", rows=()):
    return {"question": question, "asked": question, "view": "silver.ward", "verdict": "right", "seconds": seconds, "expected": [[2]],
            "answer": {"text": text, "sql": "SELECT 2", "rows": list(rows)}}


def logged(question, minutes, price="0.0010", shared=0, attempts=1):
    return {"question": question, "asked": T + timedelta(minutes=minutes), "attempts": attempts, "calls": attempts, "tokens_in": 10, "tokens_out": 5,
            "api_cost": Decimal(price), "models": ["m"], "shared": shared}


def in_page(html):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)[1])


def test_every_run_of_business_questions_is_read_oldest_first_and_other_files_are_named(tmp_path):
    (tmp_path / "declared").mkdir()
    for name, at in (("answers-2.json", T), ("declared/answers-1.json", T - timedelta(hours=1))):
        (tmp_path / name).write_text(json.dumps([graded()]))
        os.utime(tmp_path / name, (at.timestamp(), at.timestamp()))
    (tmp_path / "probe-0.json").write_text(json.dumps([graded() | {"kind": "rows"}]))
    (tmp_path / "broken.json").write_text("[{")
    (tmp_path / "other.json").write_text('[{"name": "x"}]')
    found, other = dashboard.runs(tmp_path)
    assert [(run["name"], run["written"]) for run in found] == [("declared/answers-1", T - timedelta(hours=1)), ("answers-2", T)]
    assert other == ["broken.json", "other.json", "probe-0.json"]


def test_a_question_has_the_cost_of_its_own_run_only():
    one, two = {"written": T, "results": [graded()]}, {"written": T + timedelta(hours=1), "results": [graded(), graded("How many beds?")]}
    dashboard.add_costs([one, two], [logged("How many wards?", -1, "0.0010"), logged("How many wards?", 30, "0.0500"),
                                     logged("How many wards?", 59, "0.0020"), logged("How many beds?", 59, attempts=0)])
    assert one["results"][0]["cost"]["api_cost"] == Decimal("0.0010")
    assert two["results"][0]["cost"]["api_cost"] == Decimal("0.0020")  # the one asked between the runs belongs to neither
    assert "cost" not in two["results"][1]  # logged, with no call kept: not costed at nothing


def test_a_question_does_not_take_the_cost_of_the_run_before():
    """Questions asked side by side make the sum of their seconds reach past the run's start."""
    one = {"written": T, "results": [graded()]}
    two = {"written": T + timedelta(minutes=5), "results": [graded(seconds=300), graded("How many beds?", seconds=300)]}
    dashboard.add_costs([one, two], [logged("How many wards?", -1)])
    assert "cost" in one["results"][0]
    assert "cost" not in two["results"][0]


def test_the_page_masks_an_identifier_and_no_answer_ends_its_data():
    hostile = "</script><script>alert(1)</script>"
    html = dashboard.page([{"name": "r", "written": T, "results": [graded(text=hostile, rows=[{"security": "ZZZZZZ104", "beds": 12}])]}])
    [run] = in_page(html)
    assert run["results"][0]["answer"]["text"] == hostile
    assert run["results"][0]["answer"]["rows"][0]["beds"] == 12
    assert "ZZZZZZ104" not in html
