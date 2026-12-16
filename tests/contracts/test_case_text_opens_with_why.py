"""A catalog quality case says why it is needed before it says how it is set up; invented rule."""
from bezalel.rules import catalog


def test_the_description_opens_with_the_reason_the_check_is_needed():
    rule = {"id": "period_start_not_after_end", "check": "not_after", "column": "period_start", "on_fail": "flag",
            "why": "A reported period starts on or before the day it ends (validity)."}

    case = catalog._quality_case("svc.db.schema.t", {"period_start"}, "t.period_start", "check", rule, "v1", "rules/x.yaml")

    assert case["description"].startswith("A reported period starts on or before the day it ends (validity).")
    assert "Id `period_start_not_after_end`." in case["description"]
