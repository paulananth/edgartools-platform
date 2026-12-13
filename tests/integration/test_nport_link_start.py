"""Real PG16: an N-PORT ISSUED_BY link starts at its filing (tickets 100, 113).

The real chain on invented holdings: the holdings, issuer and filing source
extracts, reduce.yaml, issuer-reduce.yaml, combine.yaml, mdm.prepare, the
Dataset Contract, then the Merge Stage on a disposable PostgreSQL 16. The
ISSUED_BY link states as its start the earliest filing date of the holdings
that name its issuer (operator, 2026-10-19: "use the filing date or quarter
date or inception date"); the quarter dates nothing in MDM ("if at all it
should be captured in silver not on mdm"); a later quarter keeps the start and
a backfilled earlier one moves it back ("if issued by already exist do not
overight"; "Keep the earlier date"). Invented values only.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts
from edgar_warehouse.mdm.evidence import subject_key
from edgar_warehouse.rules import files
from tests.integration import test_mdm_postgres as core
from tests.support import policy_layers
from tests.support import masters, source_chain as chain


NAME, CODE, GLEIF, ADV = "sec.nport.security", "sec.nport.security.v2", "gleif.level1.v1", "iapd.adv.custodians.v1"
FOLDER = files.sources_root() / NAME
LEI = "9999000000EXAMPLE016"  # invented, check digits valid
COLUMNS = ["ACCESSION_NUMBER", "HOLDING_ID", "ISSUER_NAME", "ISSUER_LEI", "ISSUER_TITLE", "ISSUER_CUSIP"]
HOLDINGS = [["A-1", "1", "Example Corp", LEI, "Common", "ZZ0000013"],
            ["A-2", "2", "Example Corp", LEI, "Common", "ZZ0000013"],
            ["A-1", "3", "Other Inc", "", "Common", "ZZ0000021"]]
# Each filing's date as SEC writes it; the link starts at the earlier, 28 May.
FILINGS = {"A-1": "05-JUN-2026", "A-2": "28-May-2026"}
Q2, Q3 = "2026-06-30T00:00:00+00:00", "2026-09-30T00:00:00+00:00"
MAY28, AUG14 = "2026-05-28T00:00:00+00:00", "2026-08-14T00:00:00+00:00"


def capture(root: Path, holdings: list[list[str]], filings: dict[str, str] = FILINGS) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "nport.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("FUND_REPORTED_HOLDING.tsv", "\n".join("\t".join(r) for r in [COLUMNS, *holdings]) + "\n")
        z.writestr("IDENTIFIERS.tsv", "HOLDING_ID\tIDENTIFIER_ISIN\n")
        z.writestr("SUBMISSION.tsv", "ACCESSION_NUMBER\tFILING_DATE\n"
                   + "".join(f"{a}\t{d}\n" for a, d in filings.items()))
    return path


def read(store, root, contract_file, raw, period, lookups=None):
    root.mkdir(parents=True, exist_ok=True)
    body = {"source": NAME, **files.load(FOLDER / contract_file)}
    context = store.put(root.as_uri(), {"version": 1, "input": raw, "values": {"period": period} if period else {}})
    entry = {"input": raw, "context": context}
    if lookups is not None:
        if contract_file == "source.yaml":  # the holdings reading declares every set its tables read
            lookups = {"sedol": [], "loanx": [], "figi": [], "series": [], "filed": [], **lookups}
        entry["lookups"] = store.put(root.as_uri(), {"version": 1, "input": raw, "sets": lookups})
    return chain.read(store, root, body, [entry], 3 if lookups is not None else 2)


def combine(store, root, contract_file, readings):
    return chain.combine(store, root, FOLDER / contract_file, readings)


def recorded(store, root, combined, batch="first"):
    """record.yaml over the combine's pieces (ticket 120): each Security row as its record."""
    root.mkdir(parents=True, exist_ok=True)
    pieces = [store.put(root.as_uri(), {"tables": a["tables"]}) for a in store.json(combined)["artifacts"]]
    return chain.read(store, root, files.load(FOLDER / "record.yaml"), [
        {"input": p, "context": store.put(root.as_uri(), {"version": 1, "input": p, "values": {"batch": batch}})}
        for p in pieces], 2)


def filed_pairs(store, root, raw) -> list[list[str]]:
    """Each filing's accession number and date (filings.yaml), the issuer reading's `filed` set."""
    reading = read(store, root / "filings", "filings.yaml", raw, None)
    rows = [row for artifact in store.json(reading)["artifacts"] for part in artifact.get("partitions", [])
            for row in store.json(part["receipt"])["tables"]["filed"]]
    rows += [row for artifact in store.json(reading)["artifacts"] for row in artifact.get("tables", {}).get("filed", [])]
    return [[row["accession_number"], row["filed"]] for row in rows if row["filed"]]


def issuers(store, root, raw, isin, period, series=()):
    """The holdings source extract with its issuer tables, each holding with its filing's date, else the
    quarter's; `series` pairs each fund series' LEI with its SEC series id (sec.nport.fund's reading)."""
    return read(store, root / "issuers", "source.yaml", raw, period,
                lookups={"isin": isin, "sedol": [], "loanx": [], "figi": [], "series": list(series),
                                  "filed": filed_pairs(store, root, raw)})


def prepared_records(root: Path, period: str, revision: int | None = None,
                     rows: list[list[str]] = HOLDINGS, series: tuple[list[str], ...] = (),
                     filings: dict[str, str] = FILINGS) -> list[dict]:
    """The quarter's Security assertions, through the real chain; `series`
    pairs each fund series' LEI with its SEC series id."""
    store = Artifacts()
    zipped = capture(root, rows, filings)
    raw = store.put_bytes((root / "capture.zip").as_uri(), zipped.read_bytes())
    holdings = read(store, root / "holdings", "source.yaml", raw, period, lookups={"isin": []})
    issuer_reading = issuers(store, root, raw, [], period, series)
    # The quarter dates nothing in MDM (ticket 113); quarters that follow
    # one another are revisions of one publication (ticket 101).
    return security_records(store, root, holdings, issuer_reading, batch_id=f"check-{period[:10]}",
                            **({} if revision is None else {"publication_key": f"nport:{period[:10]}",
                                                            "revision": str(revision)}))


def security_records(store, root: Path, holdings, issuer_reading, *, batch_id: str, batch: str = "first",
                     **publication) -> list[dict]:
    """The Security chain after the holdings and issuer source extracts: reduce.yaml,
    issuer-reduce.yaml, combine.yaml, record.yaml, mdm.prepare and the contract's records.
    One place for the steps every N-PORT Security test runs (GoF review, ticket 138)."""
    securities = combine(store, root / "reduce", "reduce.yaml", {"holdings": holdings})
    reduced = combine(store, root / "issuer-reduce", "issuer-reduce.yaml", {"issuers": issuer_reading})
    combined = combine(store, root / "combine", "combine.yaml", {"securities": securities, "issuers": reduced})
    prepared = chain.prepare(store, root / "mdm", recorded(store, root / "record", combined, batch), {
        "table": "security", "record_column": "record", "dataset": CODE, "policy": "0" * 64, "processing": "p" * 64, "consumer": "check",
        "batch_id": batch_id, "as_of": "2026-10-16T00:00:00+00:00", **publication})
    return chain.records(store, root / "mdm", prepared, CODE, files.source(NAME)["dataset_contracts"][CODE]["contract"])


def policy_body() -> dict:
    # The ADV custodian LEI rule (ticket 76) is on in the live policy; the issuer LEI rule,
    # and N-PORT's two Security rules waiting for their switch-on (ticket 138), are
    # switched on here for the test only.
    body = policy_layers.with_rules_on(files.policy(), "company", "gleif-issuer-lei")
    return policy_layers.with_rules_on(body, "security", "nport-security-cusip", "nport-security-isin")


def mastered_issuer(database):
    """The policy, and the issuer's Company: an ADV custodian gives it the LEI, and the issuer's GLEIF record joins it."""
    policy = policy_body()
    masters.seed(database.application, [core.source(key="custodian", source_code=ADV, fields={"name": "Example Corp"},
                                                    identifiers={"lei": LEI})], policy)
    masters.seed(database.application, [core.source(key=LEI, source_code=GLEIF, fields={"name": "Example Corp"},
                                                    identifiers={"lei": LEI},
                                                    provenance={"matching": {"nport_issuer": True}})], policy)
    return policy


def issued_by(database, policy, last=None):
    return masters.links(database.application, policy, as_of="2026-10-16T00:00:00+00:00", of_type="ISSUED_BY", last=last)


def starts(link):
    return [(p["valid_from"], p["valid_from_basis"]) for p in link["periods"]]


def test_an_issued_by_link_starts_at_its_earliest_filing(database, tmp_path):
    q2 = prepared_records(tmp_path / "q2", Q2)
    linked = [r for r in q2 if any(l["type"] == "ISSUED_BY" for l in r.get("relationships") or [])]
    assert len(q2) == 2 and len(linked) == 1
    policy = mastered_issuer(database)
    masters.seed(database.application, q2, policy)
    _, waiting = masters.link_run(database.application, policy, "2026-10-16T00:00:00+00:00")
    assert "unknown_relationship_start" not in waiting
    (link,) = issued_by(database, policy)
    assert starts(link) == [(MAY28, "observed")]


def test_a_later_quarter_keeps_the_start(database, tmp_path):
    q2 = prepared_records(tmp_path / "q2", Q2, revision=20262)
    q3 = prepared_records(tmp_path / "q3", Q3, revision=20263, filings={"A-1": "14-AUG-2026", "A-2": "14-AUG-2026"})
    policy = mastered_issuer(database)
    masters.seed(database.application, q2, policy)
    first = issued_by(database, policy)
    masters.seed(database.application, q3, policy)
    (link,) = issued_by(database, policy, last=first)
    assert starts(link) == [(MAY28, "observed")]


def test_a_backfilled_earlier_quarter_moves_the_start_back(database, tmp_path):
    q3 = prepared_records(tmp_path / "q3", Q3, revision=20262, filings={"A-1": "14-AUG-2026", "A-2": "14-AUG-2026"})
    q2 = prepared_records(tmp_path / "q2", Q2, revision=20263)
    policy = mastered_issuer(database)
    masters.seed(database.application, q3, policy)
    first = issued_by(database, policy)
    assert [starts(link) for link in first] == [[(AUG14, "observed")]]
    masters.seed(database.application, q2, policy)
    (link,) = issued_by(database, policy, last=first)
    assert starts(link) == [(MAY28, "observed")]


def test_a_holding_with_no_filing_date_starts_at_the_quarter(database, tmp_path):
    q2 = prepared_records(tmp_path / "q2", Q2, filings={})
    policy = mastered_issuer(database)
    masters.seed(database.application, q2, policy)
    (link,) = issued_by(database, policy)
    assert starts(link) == [(Q2, "observed")]


def test_a_filing_date_of_another_shape_is_none(tmp_path):
    store = Artifacts()
    filings = {"A-1": "5-JUN-2026", "A-2": "28-May-26"}
    raw = store.put_bytes((tmp_path / "capture.zip").as_uri(), capture(tmp_path, HOLDINGS, filings).read_bytes())
    assert filed_pairs(store, tmp_path, raw) == []


def test_an_issuer_reading_with_no_quarter_is_refused(tmp_path):
    store = Artifacts()
    raw = store.put_bytes((tmp_path / "capture.zip").as_uri(), capture(tmp_path, HOLDINGS).read_bytes())
    with pytest.raises(Exception, match="context keys differ from the declared fields"):
        issuers(store, tmp_path, raw, [], None)


def test_a_funds_share_is_issued_by_its_fund_series(tmp_path):
    """Ticket 234 (operator, 2026-11-14: "Yes", replacing "Umbrella trust", 2026-10-17):
    holdings naming a fund series and its trust give one issuer, the series' Fund
    (sec.nport.fund's record of its series id), starting at the series holdings'
    earliest filing; the holding naming the trust counts for nothing. Without the
    series pair the two LEIs leave the Security with no link."""
    trust, series = "9999000000EXAMPLE113", "S000000001"  # invented
    holdings = [["A-1", "1", "Example Fund", LEI, "ETF", "ZZ0000013"],
                ["A-1", "2", "Example Fund", LEI, "ETF", "ZZ0000013"],
                ["A-2", "3", "Example Trust", trust, "ETF", "ZZ0000013"]]
    (linked,) = prepared_records(tmp_path / "with", Q2, rows=holdings, series=([LEI, series],))
    def issued(record):
        return [(l["target_subject"], l["valid_from"]) for l in record.get("relationships") or []
                if l["type"] == "ISSUED_BY"]

    assert issued(linked) == [(subject_key("sec.nport.fund.v1", series), "2026-06-05T00:00:00+00:00")]
    (unpaired,) = prepared_records(tmp_path / "without", Q2, rows=holdings)
    assert issued(unpaired) == []
