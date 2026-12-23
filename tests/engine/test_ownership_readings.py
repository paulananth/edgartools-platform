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
from tests.support.ownership_documents import document, sgml_submission as sample_submission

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


FILING = files.load(files.sources_root() / "sec.filing" / "insider-filing-sgml.yaml")
OBSERVED = "2026-01-08T00:00:00+00:00"


def filing_row(form: str, *, cik="0000000001", period="2026-01-05") -> dict:
    body = filing(date=period).replace(b"<issuerCik>0000000001</issuerCik>", f"<issuerCik>{cik}</issuerCik>".encode())
    sgml = submission(document(b"form4.xml", b"<XML>\n" + body + b"</XML>"),
                      header=(f"ACCESSION NUMBER:\t{ACCESSION}\nCONFORMED SUBMISSION TYPE:\t{form}\n"
                              f"FILED AS OF DATE:\t{FILED}\n").encode())
    (row,) = SourceEngine(FILING).read(sgml, context={"observed_at": OBSERVED}).tables["filing"]
    return row
