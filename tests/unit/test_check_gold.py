"""The Gold check's measures: a link's resolved share once held-back keys leave the count, and a masked identifier found
in a value or inside one. Every value here is invented."""
from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

from edgar_warehouse.mdm import identifier_types

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("check_gold", ROOT / "skills/production-support/scripts/check_gold.py")
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


def test_a_held_back_key_leaves_the_link_s_count():
    # 100 keys given; 30 rows of one unresolved key are held back, 2 rows of another are not: 68 of 70 resolve.
    measure = check.resolution(100, {"0000000001": 30, "0000000002": 2}, {"0000000001"}, Decimal("0.99"))
    assert measure == {"given": 100, "held_back": 30, "in_scope": 70, "resolved": 68, "meets": False}
    assert check.resolution(100, {"0000000001": 30}, {"0000000001"}, Decimal("0.99"))["meets"]


def test_a_masked_identifier_is_found_whole_or_inside_a_value_and_the_mask_is_not():
    kinds = {"cusip": identifier_types.load()["cusip"]}
    # 987654324 is all digits (left out); 99X12A349 is a valid CUSIP with a letter; 99X12A340 fails its check digit.
    values = ["99X12A349", "INVENTED CORP 99X12A349 CL A", "99X12A340", "987654324", "*********", None]
    assert check.shown_identifiers(values, kinds, "*********") == {"cusip": (3, 2)}  # shaped, and passing the check digit


def test_identifiers_are_shown_when_most_shaped_tokens_pass_and_not_at_the_chance_rate():
    assert check.shown(shaped=100, valid=97)
    assert not check.shown(shaped=100, valid=11)  # file names and words pass one time in ten
    assert not check.shown(shaped=0, valid=0)
