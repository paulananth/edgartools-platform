"""SEC's filer category is flagged when it carries markup; invented values, the real sec.company quality block."""
from pathlib import Path

import yaml

from bezalel.mdm import quality

RULES = yaml.safe_load(Path("arks/finance/sources/sec.company/quality.yaml").read_text())
BLOCK = {"version": RULES["version"], **RULES["quality"]["sec.company.v1"]}


def flags(category):
    return quality.apply(BLOCK, {"name": "Acme Co", "category": category}, {}).get("flags", [])


def test_a_category_with_a_line_break_tag_is_flagged():
    assert "category_holds_no_html_tags" in flags("Non-accelerated filer<br>Smaller reporting company")


def test_a_plain_category_and_an_empty_one_pass():
    assert "category_holds_no_html_tags" not in flags("Large accelerated filer")
    assert "category_holds_no_html_tags" not in flags(None)


def test_the_quality_block_is_accepted():
    quality.check_quality(BLOCK)
