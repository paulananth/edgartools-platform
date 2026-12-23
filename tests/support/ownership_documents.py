"""Invented Form 4 documents and the submission file that holds them."""
from bezalel.rules import files


SAMPLE_ENVELOPE = {"start": "SAMPLE-DOCUMENT", "header": "SAMPLE-HEADER"}


def sgml_submission(*documents: bytes, header: bytes = b"ACCESSION NUMBER:\t0000000000-26-000001\n",
               envelope: dict = SAMPLE_ENVELOPE) -> bytes:
    """A submission file in the envelope a reading declares (`read.envelope`)."""
    start, block = envelope["start"].encode(), envelope["header"].encode()
    return (b"<" + start + b">x.txt : 20260102\n<" + block + b">x.hdr.sgml : 20260102\n" + header
            + b"</" + block + b">\n" + b"".join(documents) + b"</" + start + b">\n")


def document(name: bytes, text: bytes) -> bytes:
    return b"<DOCUMENT>\n<TYPE>4\n<FILENAME>" + name + b"\n<TEXT>\n" + text + b"\n</TEXT>\n</DOCUMENT>\n"


FOLDER = files.sources_root() / "sec.ownership"


XML, SGML = (files.load(FOLDER / f"ownership-{shape}.yaml") for shape in ("xml", "sgml"))


def submission(*documents: bytes, **more) -> bytes:
    """A submission file in the envelope the ownership reading declares."""
    return sgml_submission(*documents, envelope=SGML["read"]["envelope"], **more)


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
