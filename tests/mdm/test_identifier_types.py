"""Identifier types declared as rules (rebuild priorities ticket 81).

Operator, 2026-10-14: "why and why it takes so long, data profiling is not
enough", then "yes" to declaring identifier types instead of coding each one.
"""

import random
import string
import sys
from pathlib import Path

import pytest

from edgar_warehouse.mdm import identifier_types
from edgar_warehouse.mdm.activation import _check_contract
from edgar_warehouse.mdm.adapters import FORMATS
from edgar_warehouse.mdm.identifier_types import DeclarationError, declared
from edgar_warehouse.mdm.primitives import NORMALIZERS
from edgar_warehouse.mdm.store import Conflict

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "data-profiling" / "scripts"))
from profiling import identifiers as profiled  # noqa: E402

# An invented identifier type: two letters and four digits, Luhn over the letter values.
WIDGET = {
    "identifier": "widget",
    "version": 1,
    "case": "upper",
    "parts": [{"length": 2, "characters": ["letters"]}, {"length": 4, "characters": ["digits"]}],
    "check_digit": "luhn over letter values",
    "refuse_one_repeated_character": True,
}


def test_a_declaration_gives_its_check_and_its_reasons():
    widget = declared(WIDGET, "widget")
    good = next(f"AB{n:03d}{d}" for n in range(1000) for d in range(10)
                if profiled.luhn_letter_values(f"AB{n:03d}{d}"))
    assert widget.refusal(f" {good.lower()} ") == (good, None)
    assert widget.refusal("A12345")[1] == "invalid_widget"
    assert widget.refusal(good[:-1] + str((int(good[-1]) + 1) % 10))[1] == "invalid_widget_checksum"
    assert widget.normalizer_name == "normalize_identifier@widget-v1"


def test_declared_normalization_keeps_pinned_case_and_control_whitespace():
    widget = declared(WIDGET, "widget")
    assert widget.normalize("\x1c ab \x1f") == "AB"
    assert widget.normalize("\u0264") == "\u0264"


def test_a_run_of_one_character_is_refused_only_when_declared():
    assert declared({**WIDGET, "parts": [{"length": 6, "characters": ["digits"]}],
                     "check_digit": None}, "widget").refusal("000000")[1] == "invalid_widget"
    assert declared({**WIDGET, "parts": [{"length": 6, "characters": ["digits"]}], "check_digit": None,
                     "refuse_one_repeated_character": False}, "widget").refusal("000000")[1] is None


@pytest.mark.parametrize("change, said", [
    ({"identifier": "gadget"}, "the file's name"),
    ({"version": "1"}, "whole number"),
    ({"parts": []}, "lists the identifier's parts"),
    ({"parts": [{"length": 0, "characters": ["digits"]}]}, "length"),
    ({"parts": [{"length": 2, "characters": ["[A-Z]"]}]}, "one character"),
    ({"case": "lower"}, "upper or as filed"),
    ({"check_digit": "mod 13"}, "unknown check-digit family"),
    ({"pattern": "[A-Z]{2}"}, "unknown keys"),
])
def test_a_declaration_this_build_cannot_run_is_refused(change, said):
    with pytest.raises(DeclarationError, match=said):
        declared({**WIDGET, **change}, "widget")


def test_the_declared_types_are_formats_and_normalizers():
    for kind in identifier_types.TYPES.values():
        assert kind.format in FORMATS
        if kind.normalizer_name:
            assert NORMALIZERS[kind.normalizer_name] == kind.normalize
    assert {"cusip", "isin", "lei", "sec_cik", "name_id@1"} <= set(FORMATS)


def test_an_identifier_contract_may_name_a_declared_normalizer():
    contract = {
        "authority": "an issuing agency",
        "sources": ["a.source.v1"],
        "normalizer": "normalize_identifier@cusip-v1",
        "claim": {"forward": 1},
        "compatibility": {"field": "kind", "predicate": "kind_equal@1"},
    }
    _check_contract("cusip", contract)
    with pytest.raises(Conflict, match="unknown normalizer"):
        _check_contract("cusip", {**contract, "normalizer": "normalize_identifier@cusip-v9"})


# The characters each family reads, as a declaration's parts state them.
READS = {"mod 11-2": ["digits", "X"], "mod 11-10": ["digits"], "luhn": ["digits"], "damm": ["digits"]}


@pytest.mark.parametrize("family", sorted(profiled.FAMILIES))
def test_the_engine_and_profiling_agree_on_each_family(family):
    # Over values both read: upper-case letters and digits, ending in a digit; the engine's answer is
    # whether a declaration with that family keeps the value or refuses its check digit.
    rng = random.Random(family)
    alphabet = string.digits + string.ascii_uppercase
    values = ["".join(rng.choice(alphabet) for _ in range(rng.randint(2, 15))) + rng.choice(string.digits)
              for _ in range(2_000)]
    test = profiled.FAMILIES[family][0]
    readable = {
        "mod 11-2": str.isdigit, "mod 11-10": str.isdigit, "luhn": str.isdigit, "damm": str.isdigit,
        "luhn over letter digits": lambda v: not v.isdigit(),
    }.get(family, lambda v: True)
    for value in filter(readable, values):
        kind = declared({"identifier": "widget", "version": 1, "check_digit": family,
                         "parts": [{"length": len(value), "characters": READS.get(family, ["digits", "letters"])}]},
                        "widget")
        assert (kind.refusal(value)[1] is None) == test(value), (family, value)


def test_every_profiling_family_is_one_the_engine_runs():
    for family in profiled.FAMILIES:
        declared({"identifier": "widget", "version": 1, "check_digit": family,
                  "parts": [{"length": 4, "characters": ["digits"]}]}, "widget")


@pytest.mark.parametrize("family, characters", [
    ("luhn", ["digits", "letters"]),
    ("damm", ["digits", "-"]),
    ("mod 11-2", ["digits", "letters"]),
    ("luhn over letter digits", ["digits", "letters", "*"]),
])
def test_a_family_with_characters_it_cannot_read_is_refused(family, characters):
    # A value it cannot read would stop the whole run instead of setting one record aside.
    with pytest.raises(DeclarationError, match="cannot read"):
        declared({**WIDGET, "parts": [{"length": 6, "characters": characters}], "check_digit": family}, "widget")


def test_a_declared_stand_in_is_refused_as_kept():
    widget = declared({**WIDGET, "parts": [{"length": 4, "characters": ["letters"]}], "check_digit": None,
                       "stand_ins": ["none"]}, "widget")
    assert widget.refusal(" None ")[1] == "invalid_widget"
    assert widget.refusal("ABCD")[1] is None


# Each declared version's digest. A declaration changed in place would change
# what an approved Identifier Contract's normalizer does: bump its version
# (a new normalizer name) and add the new digest here instead.
PINNED = {
    ("cusip", 1): "622c3994cb2c47f427e464085ec8e06b281e6eec9ea0d62f0195ea7af307e826",
    ("isin", 1): "563fbaf4640901d001ff271df72a262eed1cf14cc96e0d8905f8bf63a52e2be1",
    ("sec_series_id", 1): "a6d53f1d27f62d67ac1d446d9322b827b8935dd37bc90a95ce4dcdc53fe46c41",
    ("sec_class_id", 1): "8865b1457273d0099d315f1cf933233a03fcd202dde58052f08e2e05ab535bbf",
    ("figi", 1): "9a15cdc28dec97a475ea09ae9b1f3b258c58fbccc88e33c9cc28eedacee24fbe",
    ("figi", 2): "040addeb2f49daa51627620eee853785764bbbd30a2ebade302475a89ae48cc3",
    ("sedol", 1): "8fa0cb7dddfcd15e892a5a74dbce6fb19c1c3da1bd9ab9559ce6fa1fb0ba6df3",
    ("loanx", 1): "781d1eb3655508412be932a9b1963a9c86932d74b9f7d6998fbfa258888752d3",
    ("ticker", 1): "469a9cdea42454f39527e893c9e3b2110d7af02eb532b69d0a3d1263538a73a5",
    ("filed_cusip", 1): "9d633cbd66ed144a664dd83572357ea139c9e786410e17e6135526142a3bb7db",
    ("pfid", 1): "493ff2722d030949f7b0037a93033faf570b089a86ec7845b7b7c69e39911e4b",
    ("issuer_symbol_id", 1): "d69cda5990a7fb11ab5699165ca633daa2014d9fa7a7ea9d81edaa34c49652ac",
    ("lei", 1): "d690d640692126a4b6f2683432d0d92a6b731ee9f20e1eb07faa5e01ced01ed7",
    ("name_id", 1): "8502b27bc2c3f9dc904ecc282c3dc1c3679fc54fb1729ca6d65a03861011cb24",
    ("name_place_id", 1): "f065c176badac85f9e06f29583064c036f6479bbf38afcfaf41093e7a9c93816",
    ("sec_cik", 1): "4d36540fac7c40fe774546db3b471ec4489b30a5bca75726134db9afe0656e1f",
    ("sec_cik", 2): "c86b602112ca496ea385ee8f80660746d3bc9532fcab7b2b502f65ae0ff649be",
    ("crd", 2): "62716b918026819ddc87971a73f9aedecbac4361f33e2bcbba8b296e6a8cdcb0",
    ("bd_number", 1): "82643a7d44b3d6685b041ac17b166996ab356db5cf5668955102cf17a1b49a0a",
}


def test_a_declared_version_is_never_changed_in_place():
    import hashlib
    import json

    from edgar_warehouse.rules import files

    for name, body in files.identifiers().items():
        seen = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        assert PINNED.get((name, body["version"])) == seen, f"{name} v{body['version']} changed: bump its version"


def test_a_type_states_its_family_length_and_checksum_reason():
    cusip, isin = identifier_types.TYPES["cusip"], identifier_types.TYPES["isin"]
    assert (cusip.family, cusip.length, cusip.checksum_reason) == ("luhn over letter values", 9, "invalid_cusip_checksum")
    assert isin.length == 12 and isin.family is not None


def test_a_figi_check_digit_doubles_from_the_left():
    # Invented values (ticket 107): the payload's second, fourth, ... characters are doubled.
    figi = identifier_types.load()["figi"]
    good = next(f"BBG00000{n:03d}{d}" for n in range(1000) for d in range(10)
                if profiled.luhn_letter_values_from_left(f"BBG00000{n:03d}{d}"))
    assert figi.refusal(f" {good.lower()} ") == (good, None)
    assert figi.refusal(good[:-1] + str((int(good[-1]) + 1) % 10))[1] == "invalid_figi_checksum"
    assert figi.normalizer_name == "normalize_identifier@figi-v2"
    # Luhn from the right doubles the other characters of an even-length value: a different rule.
    assert not profiled.luhn_letter_values(good)
    # A letter is never its check digit, in the engine or in profiling.
    lettered = good[:-1] + "B"
    assert figi.refusal(lettered)[1] is not None
    assert not profiled.luhn_letter_values_from_left(lettered)


def test_the_sec_series_id_is_s_and_nine_digits():
    # Invented values; the shape is N-PORT's (ticket 79, part 3).
    series = identifier_types.load()["sec_series_id"]
    assert series.refusal(" s000012345 ") == ("S000012345", None)
    assert series.refusal("S12345")[1] == "invalid_sec_series_id"
    assert series.refusal("C000012345")[1] == "invalid_sec_series_id"


def test_a_pfid_is_805_a_hyphen_and_ten_digits():
    # Invented values; the shape is Form ADV Schedule D 7.B's (profile of 2026-03).
    pfid = identifier_types.load()["pfid"]
    assert pfid.refusal(" 805-0000012345 ") == ("805-0000012345", None)
    for wrong in ("805-123", "580-0000012345", "8O5-0000012345", "805-00000123456", "8050000012345"):
        assert pfid.refusal(wrong)[1] == "invalid_pfid", wrong


def test_the_sec_class_id_is_c_and_nine_digits():
    # Invented values; the shape is N-CEN's share classes (ticket 234, part 3).
    share_class = identifier_types.load()["sec_class_id"]
    assert share_class.refusal(" c000012345 ") == ("C000012345", None)
    assert share_class.refusal("C12345")[1] == "invalid_sec_class_id"
    assert share_class.refusal("S000012345")[1] == "invalid_sec_class_id"


def test_a_sedol_is_six_digits_or_consonants_and_a_weighted_check_digit():
    # 0263494 is the SEDOL standard's own worked example (weights 1 3 1 7 3 9 1: sum 130).
    sedol = identifier_types.load()["sedol"]
    assert sedol.refusal(" 0263494 ") == ("0263494", None)
    assert sedol.refusal("0263495")[1] == "invalid_sedol_checksum"
    assert sedol.refusal("026349")[1] == "invalid_sedol"
    assert sedol.refusal("0A63494")[1] == "invalid_sedol"  # a vowel is not a SEDOL character
    assert sedol.refusal("0000000")[1] is not None  # a run of one character is a stand-in for none
    assert profiled.weighted_sum_1_3_1_7_3_9_1("0263494")
    assert not profiled.weighted_sum_1_3_1_7_3_9_1("0263495")


def test_a_loanx_is_lx_and_six_digits():
    loanx = identifier_types.load()["loanx"]
    assert loanx.refusal(" lx123456 ") == ("LX123456", None)
    assert loanx.refusal("LX12345")[1] == "invalid_loanx"
    assert loanx.refusal("LX123456789012")[1] == "invalid_loanx"
    assert loanx.refusal("XX123456")[1] == "invalid_loanx"


def test_a_part_may_run_from_one_character_to_its_longest():
    # A ticker is 1 to 9 letters or digits (ticket 24; the separators of a class ticker are
    # dropped by the source rules, so the declaration sees letters and digits only).
    ticker = identifier_types.load()["ticker"]
    assert ticker.refusal(" brkb ") == ("BRKB", None)
    assert ticker.refusal("A") == ("A", None)
    assert ticker.refusal("ABCDEFGHI") == ("ABCDEFGHI", None)
    assert ticker.refusal("ABCDEFGHIJ")[1] == "invalid_ticker"
    assert ticker.refusal("BRK-B")[1] == "invalid_ticker"
    assert ticker.refusal("")[1] == "invalid_ticker"


# Invented values for the declaration keys a padded number, a mod 97 code and an id made from words use.
NUMBER = {"identifier": "widget", "version": 1, "refusal": "invalid_number", "pad": "0", "refuse_all_zeros": True,
          "parts": [{"length": 1, "longest": 6, "characters": ["digits"]}]}


def test_a_short_number_is_padded_and_all_zeros_refused_with_the_declared_reason():
    number = declared(NUMBER, "widget")
    assert number.refusal(" 4021 ") == ("004021", None)
    assert number.refusal("000")[1] == "invalid_number"
    assert number.refusal("1234567")[1] == "invalid_number"
    assert number.refusal("12a4")[1] == "invalid_number"
    assert number.refusal("１２")[1] == "invalid_number"  # a full-width digit is not one of 0-9


def test_mod_97_10_reads_letters_as_10_to_35():
    # "AB12" reads as 101112; the check digits 81 make 10111281 one more than a multiple of 97.
    code = declared({"identifier": "widget", "version": 1, "check_digit": "mod 97-10",
                     "parts": [{"length": 4, "characters": ["digits", "letters"]}, {"length": 2, "characters": ["digits"]}]},
                    "widget")
    assert code.refusal("AB1281") == ("AB1281", None)
    assert code.refusal("AB1282")[1] == "invalid_widget_checksum"
    assert code.refusal("ab1281")[1] == "invalid_widget"  # kept as filed: lower case is refused


def test_compared_as_names_how_a_matching_rule_compares():
    code = declared({"identifier": "widget", "version": 1, "parts": [{"length": 4, "characters": ["letters"]}],
                     "compared_as": {"case": "upper", "characters": ["digits", "letters"]}}, "widget")
    assert code.normalize(" ab-cd ") == "ABCD"


def test_compared_as_keeps_any_decimal_digit_and_may_drop_leading_zeros():
    number = {"identifier": "widget", "version": 1, "parts": [{"length": 1, "longest": 9, "characters": ["digits"]}]}
    kept = declared({**number, "compared_as": {"characters": ["decimal digits"]}}, "widget")
    assert kept.normalize(" 00-0123 ") == "000123"
    assert kept.normalize("٣٢x") == "٣٢"  # a decimal digit of any script is kept as written
    assert kept.normalize("1²") == "1"  # a superscript two is a number, not a decimal digit
    dropped = declared({**number, "compared_as": {"characters": ["decimal digits"], "leading_zeros": "dropped"}},
                       "widget")
    assert dropped.normalize("000105958") == dropped.normalize("105958") == "105958"
    assert dropped.normalize("8-0129") == "80129"
    with pytest.raises(DeclarationError, match="leading_zeros"):
        declared({**number, "compared_as": {"leading_zeros": "sometimes"}}, "widget")


MADE = {"identifier": "pair_id", "version": 3, "refusal": "invalid_pair", "hash": "sha256",
        "made_from": [{"fields": ["name"], "as": "words", "joined_by": " "},
                      {"fields": ["code"], "as": "written"},
                      {"fields": ["town", "land"], "as": "words", "joined_by": "", "when_empty": "no id"}]}


def test_an_id_made_from_words_hashes_its_format_name_and_parts():
    import hashlib

    made = declared(MADE, "pair_id")
    assert made.format == "pair_id@3" and made.normalizer_name is None
    expected = hashlib.sha256("pair_id@3\x1fstrasse no 2\x1f0042\x1fnorthwest".encode()).hexdigest()
    assert made.refusal({"name": "STRAẞE  No.2", "code": " 00 42", "town": "North", "land": "West"}) == (expected, None)
    assert made.refusal({"name": "Strasse no 2", "code": "0042"}) == ("", None)  # no place: no id
    assert made.refusal({"name": "--", "code": "0042", "town": "North"})[1] == "invalid_pair"
    assert made.refusal({"name": "A", "town": "North"})[1] == "invalid_pair"
    assert made.refusal("not a mapping")[1] == "invalid_pair"


@pytest.mark.parametrize("change, said", [
    ({"hash": "md5"}, "sha256"),
    ({"made_from": [{"as": "letters"}]}, "words or written"),
    ({"made_from": [{"as": "words", "when_empty": "skip"}]}, "refuse or no id"),
    ({"case": "upper"}, "unknown keys"),
])
def test_a_made_id_this_build_cannot_run_is_refused(change, said):
    with pytest.raises(DeclarationError, match=said):
        declared({**MADE, **change}, "pair_id")


def test_a_declaration_is_checked_once_into_a_handle_that_formats_each_value():
    import datetime
    import json

    import source_contract

    number = source_contract.IdentifierType(json.dumps(NUMBER))
    assert json.loads(number.summary())["format"] == "widget"
    assert number.format(" 4021 ") == ("004021", None)
    assert number.format(4021) == ("004021", None)
    assert number.format(None) == (None, "invalid_number")
    assert number.format(["4021"]) == (None, "invalid_number")
    made = source_contract.IdentifierType(json.dumps(MADE))
    assert made.format({"name": "Strasse no 2", "code": "0042"}) == ("", None)
    # Any other object is read by its text, as Python writes it.
    assert made.format({"name": datetime.date(2026, 1, 2), "code": "1", "town": "X"})[0] == declared(MADE, "pair_id").refusal(
        {"name": "2026-01-02", "code": "1", "town": "X"})[0]
    with pytest.raises(ValueError, match="unknown keys"):
        source_contract.IdentifierType(json.dumps({**NUMBER, "other": 1}))


def test_the_handle_reads_each_kind_of_python_value_as_json_does():
    import json

    import source_contract

    number = source_contract.IdentifierType(json.dumps(NUMBER))
    assert number.format(True) == (None, "invalid_number")  # a truth value's text is True
    assert number.format(4021.0) == (None, "invalid_number")  # a float's text is 4021.0
    assert number.format(10**25) == (None, "invalid_number")  # beyond 64 bits: a float, 1e+25
    assert number.format(("4021",)) == (None, "invalid_number")  # a tuple is a list

    class Code(str):
        pass

    assert number.format(Code("17")) == ("000017", None)
    with pytest.raises(ValueError):
        number.format(float("nan"))
    looped = []
    looped.append(looped)
    with pytest.raises(ValueError, match="nested too deep"):
        number.format(looped)
    made = source_contract.IdentifierType(json.dumps(MADE))
    # A field that is false holds no text; the text "False" is a word.
    assert made.format({"name": False, "code": "1", "town": "X"}) == (None, "invalid_pair")
    assert made.format({"name": "False", "code": "1", "town": "X"})[1] is None
