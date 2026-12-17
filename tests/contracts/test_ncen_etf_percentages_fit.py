"""The ETF table's creation and redemption percentages hold what the deliveries carry: up to 4 integer digits and 17 decimal places."""

import re
from pathlib import Path

import yaml

SPEC = Path(__file__).resolve().parents[2] / "arks/finance/sources/sec.ncen.fund/silver-ncen_fund_etf.yaml"
PERCENTAGES = [f"{side}_{kind}_pct_{cash}" for side in ("purchased", "redeemed") for kind in ("avg", "stdv") for cash in ("cash", "non_cash")]


def test_each_percentage_column_holds_four_integer_digits_and_seventeen_decimals():
    columns = {column["name"]: column["type"] for column in yaml.safe_load(SPEC.read_text())["columns"]}
    for name in PERCENTAGES:
        precision, scale = map(int, re.fullmatch(r"DECIMAL\((\d+),(\d+)\)", columns[name]).groups())
        assert scale >= 17 and precision - scale >= 4, name
