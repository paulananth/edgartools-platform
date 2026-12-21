"""A 13F capture takes each holdings report's one table, and each filing manager's own list of filings."""
import importlib.util
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("sec_daily_capture", ROOT / "scripts/ops/sec_daily_capture.py")
daily = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = daily
spec.loader.exec_module(daily)

DAY, NOW = date(2026, 2, 3), datetime(2026, 2, 4, 12, tzinfo=timezone.utc)


def line(form, name, cik, number):
    return f"{form:<12}{name:<62}{cik:<12}20260203    edgar/data/{cik}/{number}.txt\n"


INDEX = ("Form Type   Company Name                                                  CIK         Date Filed  File Name\n" + "-" * 140 + "\n"
         + line("13F-HR", "INVENTED MANAGER", 9000001, "0009000001-26-000001")
         + line("13F-NT", "INVENTED NOTICE", 9000002, "0009000002-26-000001")
         + line("8-K", "INVENTED ISSUER", 9000003, "0009000003-26-000001"))


def captured(tmp_path, monkeypatch, source, answers):
    """The files one day's capture writes, and each address it asked."""
    asked = []

    def get(url):
        asked.append(url)
        return INDEX.encode() if "form.20260203.idx" in url else answers.get(url.rpartition("/")[2])

    monkeypatch.setattr(daily, "next_folder", lambda *_: "family/daily-20260203")
    daily.capture(str(tmp_path), [DAY], get, lambda: NOW, source=source)
    receipts = [json.loads(each)["key"] for each in (tmp_path / "family/daily-20260203/receipts.jsonl").read_text().splitlines()]
    return receipts, asked


@pytest.mark.parametrize("name", ["holdings.xml", "HOLDINGS.XML"])
def test_a_holdings_table_is_taken_whatever_the_case_of_its_extension(tmp_path, monkeypatch, name):
    listing = {"directory": {"item": [{"name": "primary_doc.xml"}, {"name": "0009000001-26-000001.txt"}, {"name": name}]}}
    receipts, asked = captured(tmp_path, monkeypatch, "sec.thirteenf.securities", {"index.json": json.dumps(listing).encode(), name: b"<informationTable/>"})
    assert [each for each in receipts if "index" not in each] == ["cik=9000001/accession=0009000001-26-000001/information_table.xml"]
    assert not any("primary_doc" in url for url in asked)


TWO_REPORTS = INDEX + line("13F-HR", "INVENTED SECOND MANAGER", 9000004, "0009000004-26-000001")


def day_of(tmp_path, monkeypatch, listings, tables):
    """A capture of one day whose index names two holdings reports: (what it counted, the tables it wrote)."""
    def get(url):
        if "form.20260203.idx" in url:
            return TWO_REPORTS.encode()
        cik = url.split("/data/")[1].split("/")[0]
        return listings.get(cik) if url.endswith("index.json") else tables.get(url.rpartition("/")[2])

    monkeypatch.setattr(daily, "next_folder", lambda *_: "family/daily-20260203")
    done, = daily.capture(str(tmp_path), [DAY], get, lambda: NOW, source="sec.thirteenf.securities")
    receipts = [json.loads(each)["key"] for each in (tmp_path / "family/daily-20260203/receipts.jsonl").read_text().splitlines()]
    return done, [each for each in receipts if "index" not in each]


def listing(*names):
    return json.dumps({"directory": {"item": [{"name": "primary_doc.xml"}, *({"name": name} for name in names)]}}).encode()


@pytest.mark.parametrize("first", [listing(), None])
def test_a_holdings_report_whose_table_cannot_be_had_is_counted_and_the_next_is_taken(tmp_path, monkeypatch, first):
    """The first report's listing names no table, or the SEC has no listing for it."""
    done, written = day_of(tmp_path, monkeypatch, {"9000001": first, "9000004": listing("second.xml")}, {"second.xml": b"<informationTable/>"})
    assert written == ["cik=9000004/accession=0009000004-26-000001/information_table.xml"]
    assert done["missing"] == 1


def test_a_captured_day_says_how_many_of_its_reports_the_load_cannot_read(tmp_path, monkeypatch, capsys):
    """The second table's last closing tag is missing, as one was filed."""
    listings = {"9000001": listing("one.xml"), "9000004": listing("second.xml")}
    done, written = day_of(tmp_path, monkeypatch, listings, {"one.xml": b"<informationTable></informationTable>", "second.xml": b"<informationTable>"})
    assert (len(written), done["refused"]) == (2, 1)
    assert "cik=9000004/accession=0009000004-26-000001/information_table.xml: malformed" in capsys.readouterr().err


def test_a_report_that_lists_two_tables_stops_the_date_even_when_one_cannot_be_had(tmp_path, monkeypatch):
    listings = {"9000001": listing("one.xml", "two.xml"), "9000004": listing("second.xml")}
    with pytest.raises(ValueError, match="several files"):
        day_of(tmp_path, monkeypatch, listings, {"two.xml": b"<informationTable/>", "second.xml": b"<informationTable/>"})
    assert not (tmp_path / "family/daily-20260203/receipts.jsonl").exists()


def test_the_filing_list_of_each_manager_that_filed_a_13f_is_taken_and_of_no_other_company(tmp_path, monkeypatch):
    receipts, asked = captured(tmp_path, monkeypatch, "sec.thirteenf.filings", {"CIK0009000001.json": b"{}", "CIK0009000002.json": b"{}"})
    assert sorted(each for each in receipts if "submissions" in each) == [
        f"warehouse/bronze/submissions/sec/cik={cik}/main/2026/02/04/CIK{cik:010d}.json" for cik in (9000001, 9000002)]
    assert not any("9000003" in url for url in asked)
