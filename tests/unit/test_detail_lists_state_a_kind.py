"""A Dataset Contract with detail lists states a kind: its own, or the kind of its classification rule (OpenFIGI's)."""

import pytest

from edgar_warehouse.mdm.store import _check_details

READING = {"read": {"tables": {"mapped": {"columns": {"details": {}}}}}}


def adapter(**more):
    return {"detail_keys": {"listings": "figi"}, "reading": READING, **more}


@pytest.mark.parametrize("more", [{"kind": "security"}, {"classification": {"kind": "security", "rule_id": "r", "version": "v"}}])
def test_a_kind_stated_directly_or_by_the_classification_rule_is_accepted(more):
    _check_details(adapter(**more))


@pytest.mark.parametrize("more", [{}, {"classification": {"rule_id": "r", "version": "v"}}])
def test_detail_lists_without_any_stated_kind_are_refused(more):
    with pytest.raises(ValueError, match="stated kind"):
        _check_details(adapter(**more))
