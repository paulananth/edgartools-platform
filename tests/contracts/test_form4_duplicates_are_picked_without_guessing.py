"""Which Form 4 Securities are offered to a steward's join: only where nothing is left to guess. Invented."""
import importlib.util
from pathlib import Path

import pytest

from bezalel.rules import files

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("form4_duplicates",
                                              ROOT / "arks/finance/skills/security-master/scripts/form4_duplicates.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
NAMES_STOCK = script.title_test(files.load(files.sources_root() / "sec.ownership" / "ownership-security-sgml.yaml"))
FORM4, OTHER = script.FORM4, "openfigi.security.v4"
CASE = {"held": {"f": [(FORM4, "a1", "1")]}, "company_of": {"1": "co"}, "issued": {"co": {"s", "f"}},
        "securities": {"s": ("INVENTED CO", "Common Stock", None)}, "titles": {"a1": {"Common Stock"}}}


def picked(**change):
    return script.pick(**{**CASE, **change}, names_stock=NAMES_STOCK)


def test_the_companys_one_common_stock_takes_the_form_4_security():
    assert picked()[0] == [["s", "f"]]


@pytest.mark.parametrize("change, why", [
    ({"company_of": {}}, "no one company"),
    ({"issued": {"co": {"f"}}}, "company has no other named Security"),
    ({"issued": {"co": {"s", "t", "f"}}, "securities": {"s": ("A", "Common Stock", None), "t": ("B", "Common Stock", None)}},
     "company has several other Securities"),
    ({"securities": {"s": ("INVENTED CO", "PUBLIC", "Warrant")}}, "the other is not a common stock"),
    ({"securities": {"s": ("INVENTED CO - CLASS A", "Common Stock", None)}}, "the other names a class"),
    ({"titles": {"a1": {"Series A Preferred Stock"}}}, "a filed title is not plain common stock"),
    ({"titles": {"a1": {"Class B Common Stock"}}}, "a filed title is not plain common stock"),
    ({"titles": {"a1": {"Common Stock", "Series A Preferred Stock"}}}, "a filed title is not plain common stock"),
    ({"titles": {"a1": {"Common Stock, Ser A"}}}, "a filed title is not plain common stock"),
    ({"titles": {}}, "a filed title is not plain common stock"),
    ({"securities": {"s": ("INVENTED CO CL.A", "Common Stock", None)}}, "the other names a class"),
    ({"securities": {"s": ("INVENTED CO - B", "Common Stock", None)}}, "the other names a class"),
])
def test_anything_left_to_guess_holds_the_pair_out(change, why):
    pairs, report = picked(**change)
    assert pairs == [] and report["held out"] == {why: 1}


def test_two_form_4_securities_of_one_company_are_both_held_out():
    pairs, report = picked(held={"f": [(FORM4, "a1", "1")], "g": [(FORM4, "a1", "1")]},
                           issued={"co": {"s", "f", "g"}})
    assert pairs == [] and report["held out"] == {"company has several Securities made by Form 4": 2}


def test_a_common_stock_by_its_title_takes_the_form_4_security_whatever_its_type():
    assert picked(securities={"s": ("INVENTED CO", "PUBLIC", "Common Stock")})[0] == [["s", "f"]]


def test_a_security_another_source_also_holds_is_not_offered():
    pairs, report = picked(held={"f": [(FORM4, "a1", "1"), (OTHER, None, None)]})
    assert pairs == [] and report["securities made by Form 4 alone"] == 0
