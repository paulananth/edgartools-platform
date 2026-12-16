"""A private fund's name with no letter is flagged; the real iapd.adv.fund quality block, invented names."""
from pathlib import Path

import yaml

from bezalel.mdm import quality

RULES = yaml.safe_load(Path("arks/finance/sources/iapd.adv.fund/quality.yaml").read_text())
BLOCK = {"version": RULES["version"], **RULES["quality"]["iapd.adv.fund.v1"]}


def flags(name):
    return quality.apply(BLOCK, {"name": name}, {}).get("flags", [])


def test_a_name_of_digits_and_marks_is_flagged():
    for name in ("12345", "#1 - 2", "(2020)"):
        assert "fund_name_has_a_letter" in flags(name), name


def test_names_with_a_letter_pass_in_any_script():
    for name in ("Acme Growth Fund LP", "Fonds Étoile 2", "ファンド 3"):
        assert flags(name) == [], name


def test_the_block_is_accepted():
    quality.check_quality(BLOCK)
