"""The ownership readings (`sources/sec.ownership/`, profiling ticket 07).

A Form 3, 4 or 5 document is read the same way captured as bare XML (the
accession number from the caller) and inside the SGML submission file (the accession number
from its header). Dates are calendar dates; flags are XML Schema booleans and
any other spelling refuses the filing (operator, 2026-10-13); a transaction
code outside the SEC's list refuses it too. Every name and number here is
invented.
"""


from bezalel.mdm import adapters
from bezalel.rules import files
from bezalel.rules.source_engine import SourceEngine
from tests.support.ownership_documents import document
from tests.support.ownership_documents import XML, SGML, submission, ACCESSION, filing, FILED


def bare(body: bytes, filed: str | None = FILED) -> dict:
    return SourceEngine(XML).read(body, context={"accession_number": ACCESSION, "filed": filed}).tables


def wrapped(body: bytes) -> dict:
    sgml = submission(document(b"form4.xml", b"<XML>\n" + body + b"</XML>"), document(b"ex.txt", b"TEXT"),
                      header=f"ACCESSION NUMBER:\t{ACCESSION}\nFILED AS OF DATE:\t{FILED}\n".encode())
    return SourceEngine(SGML).read(sgml).tables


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
