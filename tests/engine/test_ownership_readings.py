"""The ownership readings (`sources/sec.ownership/`, profiling ticket 07).

A Form 3, 4 or 5 document is read the same way captured as bare XML (the
accession number from the caller) and inside the SGML submission file (the accession number
from its header). Dates are calendar dates; flags are XML Schema booleans and
any other spelling refuses the filing (operator, 2026-10-13); a transaction
code outside the SEC's list refuses it too. Every name and number here is
invented.
"""
import hashlib
import json

import pytest

from edgar_warehouse.mdm import adapters
from edgar_warehouse.rules import files
from edgar_warehouse.rules.source_engine import SourceEngine, SourceRejected
from tests.engine.test_sgml_container import document, submission as sample_submission

FOLDER = files.sources_root() / "sec.ownership"
XML, SGML = (files.load(FOLDER / f"ownership-{shape}.yaml") for shape in ("xml", "sgml"))
SECURITY = files.load(FOLDER / "ownership-security-sgml.yaml")


def submission(*documents: bytes, **more) -> bytes:
    """A submission file in the envelope the ownership reading declares."""
    return sample_submission(*documents, envelope=SGML["read"]["envelope"], **more)
ACCESSION = "0000000000-26-000001"


def filing(*, date="2026-01-05", swap="0", code="P", director="1", coding=True, flag="0", root="ownershipDocument",
           symbol="EXW") -> bytes:
    coded = (f"<transactionCoding><transactionFormType>4</transactionFormType><transactionCode>{code}</transactionCode>"
             f"<equitySwapInvolved>{swap}</equitySwapInvolved></transactionCoding>") if coding else ""
    return f"""<?xml version="1.0"?>
<{root}>
 <schemaVersion>X0508</schemaVersion><documentType>4</documentType><periodOfReport>{date}</periodOfReport>
 <notSubjectToSection16>{flag}</notSubjectToSection16><aff10b5One>true</aff10b5One>
 <issuer><issuerCik>0000000001</issuerCik><issuerName>Example Widgets Inc</issuerName><issuerTradingSymbol>{symbol}</issuerTradingSymbol></issuer>
 <reportingOwner>
  <reportingOwnerId><rptOwnerCik>0000000002</rptOwnerCik><rptOwnerName>Sample Holder</rptOwnerName></reportingOwnerId>
  <reportingOwnerRelationship><isDirector>{director}</isDirector></reportingOwnerRelationship>
 </reportingOwner>
 <nonDerivativeTable>
  <nonDerivativeTransaction>
   <securityTitle><value>Common Stock</value></securityTitle>
   <transactionDate><value>{date}</value></transactionDate>
   {coded}
   <transactionAmounts><transactionShares><value>100</value></transactionShares>
    <transactionPricePerShare><value>10.50</value></transactionPricePerShare>
    <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
   <postTransactionAmounts><sharesOwnedFollowingTransaction><value>1100</value></sharesOwnedFollowingTransaction></postTransactionAmounts>
   <ownershipNature><directOrIndirectOwnership><value>D</value></directOrIndirectOwnership></ownershipNature>
  </nonDerivativeTransaction>
 <nonDerivativeHolding>
   <securityTitle><value>Common Stock</value></securityTitle>
   <postTransactionAmounts><sharesOwnedFollowingTransaction><value>500</value></sharesOwnedFollowingTransaction></postTransactionAmounts>
   <ownershipNature><directOrIndirectOwnership><value>I</value></directOrIndirectOwnership></ownershipNature>
  </nonDerivativeHolding>
 </nonDerivativeTable>
 <footnotes><footnote id="F1">An invented footnote.</footnote></footnotes>
 <ownerSignature><signatureName>Sample Holder</signatureName><signatureDate>2026-01-06</signatureDate></ownerSignature>
</{root}>
""".encode()


FILED = "20260107"  # the header's FILED AS OF DATE, invented


def bare(body: bytes, filed: str | None = FILED) -> dict:
    return SourceEngine(XML).read(body, context={"accession_number": ACCESSION, "filed": filed}).tables


def wrapped(body: bytes) -> dict:
    sgml = submission(document(b"form4.xml", b"<XML>\n" + body + b"</XML>"), document(b"ex.txt", b"TEXT"),
                      header=f"ACCESSION NUMBER:\t{ACCESSION}\nFILED AS OF DATE:\t{FILED}\n".encode())
    return SourceEngine(SGML).read(sgml).tables


def test_both_shapes_declare_the_same_tables_and_references():
    for part in ("tables", "references", "reference_pins", "root", "limits"):
        assert XML["read"][part] == SGML["read"][part], part
    assert XML["read"]["context"]["accession_number"] == {"type": "text"}
    assert SGML["read"]["context"]["accession_number"] == {"type": "text", "sgml_header": "ACCESSION NUMBER"}
    assert XML["read"]["context"]["filed"] == {"type": "text", "nullable": True}
    assert SGML["read"]["context"]["filed"] == {"type": "text", "nullable": True, "sgml_header": "FILED AS OF DATE"}


def test_both_shapes_read_the_same_rows():
    tables = bare(filing())
    assert tables == wrapped(filing())
    (row,) = tables["non_derivative_transaction"]
    assert (row["accession_number"], row["position"], row["transaction_date"], row["transaction_code"], row["equity_swap_involved"],
            row["transaction_shares"]) == (ACCESSION, 1, "2026-01-05", "P", False, "100")
    assert tables["owner_record"][0]["record"]["is_director"] is True  # the capacity is MDM's, not silver's
    assert "is_director" not in tables["reporting_owner"][0]
    assert tables["ownership_document"][0]["accession_number"] == ACCESSION
    assert tables["footnote"] == [{"accession_number": ACCESSION, "footnote_id": "F1", "text": "An invented footnote."}]


def test_a_date_with_an_offset_reads_as_its_calendar_date():
    tables = bare(filing(date="2026-01-05-05:00"))
    assert tables["ownership_document"][0]["period_of_report"] == "2026-01-05"
    assert tables["non_derivative_transaction"][0]["transaction_date"] == "2026-01-05"


@pytest.mark.parametrize("spelling, value", [("0", False), ("false", False), ("1", True), ("true", True)])
def test_the_four_boolean_spellings(spelling, value):
    assert bare(filing(swap=spelling))["non_derivative_transaction"][0]["equity_swap_involved"] is value


@pytest.mark.parametrize("changed", [{"swap": "N"}, {"director": "yes"}, {"code": "Q"}])
def test_a_fifth_spelling_or_an_unknown_code_refuses_the_filing(changed):
    with pytest.raises(SourceRejected) as refused:
        bare(filing(**changed))
    assert refused.value.code == "lookup_missing"


def test_an_absent_coding_reads_as_null():
    (row,) = bare(filing(coding=False))["non_derivative_transaction"]
    assert row["transaction_code"] is None and row["transaction_code_label"] is None
    assert row["equity_swap_involved"] is None


def test_the_codes_are_the_published_rdm_version_the_reading_pins():
    pin = XML["read"]["reference_pins"]["transaction_codes"]
    folder = files.ROOT / "reference" / "published" / pin["code_set"] / pin["version"]
    published = [json.loads(line) for line in (folder / "canonical.jsonl").read_text().splitlines()]
    assert json.loads((folder / "pin.json").read_text())["sha256"] == pin["sha256"]
    assert hashlib.sha256((folder / "canonical.jsonl").read_bytes()).hexdigest() == pin["sha256"]
    assert {row["code"]: row["label"] for row in published} == {
        code: row["label"] for code, row in XML["read"]["references"]["transaction_codes"].items()}


def test_the_filing_flags_and_a_holding_are_read():
    tables = bare(filing())
    document = tables["ownership_document"][0]
    assert (document["not_subject_to_section16"], document["aff10b5_one"], document["form3_holdings_reported"]) == (
        False, True, None)
    (holding,) = tables["non_derivative_holding"]
    assert (holding["position"], holding["shares_owned_following_transaction"],
            holding["direct_or_indirect_ownership"]) == (1, "500", "I")


def test_a_filing_flag_with_a_fifth_spelling_refuses():
    with pytest.raises(SourceRejected) as refused:
        bare(filing(flag="N"))
    assert refused.value.code == "lookup_missing"


def test_a_document_that_is_not_an_ownership_document_is_refused():
    with pytest.raises(SourceRejected) as refused:
        bare(filing(root="edgarSubmission"))
    assert refused.value.code == "wrong_root"


def test_each_owner_row_carries_the_filings_issuer_and_event_date():
    """The owner's Dataset Contract states its link to the issuer, dated by the filing."""
    for tables in (bare(filing(date="2026-01-05-05:00")), wrapped(filing(date="2026-01-05-05:00"))):
        (owner,) = tables["reporting_owner"]
        assert (owner["issuer_cik"], owner["period_of_report"]) == ("0000000001", "2026-01-05")
        assert tables["owner_record"][0]["record"]["is_director"] is True


def test_each_line_carries_its_filing_issuer_as_of_and_filing_date():
    """Ticket 25 (operator, 2026-10-22: "Re-scope ticket 25 to land Form 4 holdings
    in silver", "Lines + owners, as SEC"): a line holds at its transaction date,
    a holding line at the period of report; each names its issuer and filing date,
    and each owner row its record key, so silver finds the owner's Person."""
    tables = bare(filing(date="2026-01-05"))
    assert tables == wrapped(filing(date="2026-01-05"))
    (bought,) = tables["non_derivative_transaction"]
    (held,) = tables["non_derivative_holding"]
    assert (bought["line_table"], bought["issuer_cik"], bought["as_of"], bought["filed"]) == (
        "non_derivative_transaction", "0000000001", "2026-01-05", FILED)
    assert (held["line_table"], held["as_of"]) == ("non_derivative_holding", "2026-01-05")
    (owner,) = tables["reporting_owner"]
    assert owner["owner_record_key"] == f'["{ACCESSION}","0000000002"]'
    # Exactly the key MDM stores for the owner's record under its Dataset Contract.
    adapter = files.mdm_contract("sec.ownership", "sec.ownership.reporting_owner.v1")["adapter"]
    assert owner["owner_record_key"] == adapters.record_key(owner, adapter["record_key"])
    assert bare(filing(), filed=None)["non_derivative_transaction"][0]["filed"] is None


@pytest.mark.parametrize("filed, kept", [("EXW", "EXW"), (" exw ", "EXW"), ("EXW-B", "EXWB"), ("EXW.B", "EXWB"), ("EXW/B", "EXWB"),
                                          ("NONE", None), ("N/A", None), ("none", None), ("", None)])
def test_the_issuers_filed_symbol_is_a_ticker_without_separators_or_none(filed, kept):
    """Ticket 24: the security record the Form 4 route reads keeps letters and digits; a filed "NONE" or "N/A" is no symbol."""
    sgml = submission(document(b"form4.xml", b"<XML>\n" + filing(symbol=filed) + b"</XML>"),
                      header=f"ACCESSION NUMBER:\t{ACCESSION}\n".encode())
    (row,) = SourceEngine(SECURITY).read(sgml).tables["security_record"]
    assert row["record"] == {"accession_number": ACCESSION, "issuer_cik": "0000000001", "symbol": kept}


def test_the_symbol_reading_shares_the_ownership_readings_root_and_limits():
    for part in ("format", "container", "root", "limits"):
        assert SECURITY["read"][part] == SGML["read"][part], part
    assert SECURITY["read"]["context"]["accession_number"] == SGML["read"]["context"]["accession_number"]


def test_a_security_record_is_one_filing_so_later_filings_of_a_symbol_can_load_apart():
    """Bundles load apart. Without the filing in its key, a symbol filed again reaches the merge as a
    second publication of one revision, and the merge refuses it."""
    contract = files.mdm_contract("sec.ownership", "sec.ownership.security.v2")
    assert contract["adapter"]["record_key"] == ["accession_number", "issuer_cik", "symbol"]


FILING = files.load(files.sources_root() / "sec.filing" / "insider-filing-sgml.yaml")
OBSERVED = "2026-01-08T00:00:00+00:00"


def filing_row(form: str, *, cik="0000000001", period="2026-01-05") -> dict:
    body = filing(date=period).replace(b"<issuerCik>0000000001</issuerCik>", f"<issuerCik>{cik}</issuerCik>".encode())
    sgml = submission(document(b"form4.xml", b"<XML>\n" + body + b"</XML>"),
                      header=(f"ACCESSION NUMBER:\t{ACCESSION}\nCONFORMED SUBMISSION TYPE:\t{form}\n"
                              f"FILED AS OF DATE:\t{FILED}\n").encode())
    (row,) = SourceEngine(FILING).read(sgml, context={"observed_at": OBSERVED}).tables["filing"]
    return row


@pytest.mark.parametrize("form, amendment", [("4", False), ("4/A", True), ("3", False), ("5/A", True)])
def test_an_insider_filing_gives_its_filing_row_from_its_header_and_issuer(form, amendment):
    """Every insider filing has a filing row, keyed by the issuer's CIK: the issuer's own file does not list it."""
    row = filing_row(form)
    assert {**row, "amendment": row["amendment"] == "true"} == {
        "accession_number": ACCESSION, "cik": "0000000001", "form": form, "report_kind": "ownership",
        "amendment": amendment, "filing_date": FILED, "report_date": "2026-01-05", "acceptance_datetime": None,
        "file_number": None, "items": None, "primary_document": None, "observed_at": OBSERVED}


def test_an_issuer_cik_filed_without_its_zeros_keeps_ten_digits():
    assert filing_row("4", cik="1")["cik"] == "0000000001"


def test_the_filing_reading_shares_the_ownership_readings_root_and_limits():
    for part in ("format", "container", "root", "limits"):
        assert FILING["read"][part] == SGML["read"][part], part
    assert FILING["read"]["context"]["accession_number"] == SGML["read"]["context"]["accession_number"]


def test_a_filing_row_has_every_column_of_the_report_filing_table():
    spec = files.load(files.sources_root() / "sec.filing" / "silver-filing.yaml")
    assert set(filing_row("4")) == {column["name"] for column in spec["columns"]}


def test_the_insider_filings_are_read_from_the_folders_sec_ownership_loads():
    """sec.filing reads sec.ownership's captured folders: the same folders, with the same left out."""
    ownership = files.load(FOLDER / "inputs.yaml")["inputs"]
    filing = files.load(files.sources_root() / "sec.filing" / "inputs.yaml")["inputs"]
    shown = lambda entry: (entry.get("folder") or entry.get("folders"), entry.get("except"))
    assert sorted(shown(filing[f"insider-{name}"]) for name in ownership) == sorted(map(shown, ownership.values()))
