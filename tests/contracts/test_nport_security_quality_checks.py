"""N-PORT security quality: a stand-in issuer name is withheld, a non-country is flagged; the real block, invented values."""
from pathlib import Path

import yaml

from bezalel.mdm import quality

RULES = yaml.safe_load(Path("arks/finance/sources/sec.nport.security/quality.yaml").read_text())
BLOCK = {"version": RULES["version"], **RULES["quality"]["sec.nport.security.v2"]}


def outcome(**fields):
    return quality.apply(BLOCK, {"name_of_issuer": "Acme Corp", "investment_country": "US", **fields}, {})


def test_an_issuer_name_of_na_is_withheld_whatever_its_punctuation():
    for word in ("N/A", "n/a", "NA", "None"):
        assert "fields.name_of_issuer" in outcome(name_of_issuer=word).get("withheld", []), word


def test_a_real_issuer_name_is_not_withheld():
    assert outcome().get("withheld", []) == []


def test_a_country_that_is_not_an_iso_country_is_flagged():
    for word in ("N/A", "XX"):
        assert "investment_country_is_an_iso_3166_country" in outcome(investment_country=word).get("flags", []), word


def test_an_iso_country_and_an_empty_one_pass():
    assert outcome(investment_country="US").get("flags", []) == []
    assert outcome(investment_country=None).get("flags", []) == []


def test_the_block_is_accepted():
    quality.check_quality(BLOCK)
