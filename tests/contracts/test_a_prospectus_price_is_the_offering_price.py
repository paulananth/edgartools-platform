"""The price a prospectus reading returns is this offering's price: an assumed price, a past offering's price or a
pre-funded warrant's price is never taken. Invented covers."""
import io
import json
import zipfile

import pytest

from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine

CASES = [
    ("The public offering price is US$4.10 per ADS.", 4.10),
    ("Public offering price of $12.50 per share of common stock.", 12.50),
    ("Each unit has an offering price of $10.00 and consists of one share and one right.", 10.00),
    ("We are offering 5,000,000 units at an offering price of $10.00 each.", 10.00),
    ("The public offering price for each common share is US$1.75.", 1.75),
    ("Each share is offered at an offering price of US$2.80 per share, and each Pre-Funded Warrant is offered at an "
     "offering price of $2.79 per warrant.", 2.80),
    ("Each Pre-Funded Warrant is offered at an offering price of $2.79 per warrant.", None),
    ("We assume an offering price of $5.49 per share, the last reported sale price on our exchange.", None),
    ("Assuming sales of 1,000 shares at an offering price of $3.49 per share, which was the last reported price.", None),
    ("For illustrative purposes, shares are sold at an offering price of $7.77 per share.", None),
    ("On May 4, 2019, we sold shares at a public offering price of $6.00 per share.", None),
    ("We completed our initial public offering at a public offering price of $21.00 per share.", None),
    ("The units were sold at an offering price of $10.00 per unit.", None),
    ("The shares have a maximum aggregate offering price of $200,000,000.", None),
    ("Pre-funded warrants are offered at an offering price of $2.79 per share of common stock.", None),
    ("Each pre-funded warrant is offered at an offering price of $2.79 each.", None),
    ("In our 2018 private placement, the offering price of $3.00 per share was paid by investors.", None),
    ("Our initial public offering in 2019 was at an offering price of $5.00 per share.", None),
    ("Each preferred share has a public offering price of $1,000 per share.", 1000.00),
    ("Dilution to investors paying the offering price of $0.01 per share.", None),
]


def filing(sentence: str) -> bytes:
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as out:
        out.writestr("metadata.json", json.dumps({"scope": {"accession_number": "0000000000-26-000001",
                                                             "cik": "1"}, "captured_at": "2026-01-02T00:00:00Z"}))
        out.writestr("payload", f"<html><head><title>424B4</title></head><body><p>{sentence}</p></body></html>")
    return held.getvalue()


@pytest.fixture(scope="module")
def reading() -> SourceEngine:
    return SourceEngine(files.load(files.sources_root() / "sec.prospectus" / "prospectus-page.yaml"))


@pytest.mark.parametrize(("sentence", "price"), CASES)
def test_only_this_offerings_price_is_read(reading, sentence, price):
    row, = reading.read(filing(sentence)).tables["offering"]
    read = row.get("price_per_share")
    assert (None if read is None else float(read)) == price
