"""N-PORT holdings for silver, each a lookup row (ticket 79).

The real chain on invented holdings: holding.yaml (with each filing's series,
registrant, date and as-of date), and
Each row's `security_key` must be a record key the Security
contract makes from the same holdings (test_nport_isin_link's chain), so the
silver writer finds its Security by lookup; the holder is the fund series, or
the registrant for a filing naming none. Invented values only.
"""

from __future__ import annotations


import copy
import io
import zipfile
from pathlib import Path

from sqlalchemy import text

from bezalel.bookkeeping.clean.artifacts import Artifacts
from bezalel.rules import files
from bezalel.silver_writer import database as silver
from bezalel.silver_writer.cli import spec_file
from bezalel.silver_writer.sink import PostgresSink
from bezalel.silver_writer.writer import land
from tests.support import masters
from tests.integration import test_mdm_postgres as core
from tests.integration import test_nport_isin_link as isin
from tests.integration import test_nport_link_start as cusip
from tests.integration.test_silver_writer_postgres import RUNTIME, silver_database
from tests.support.patching import checked


FOLDER = cusip.FOLDER
# A-1's series filed lower-case; A-2's "N/A" is no series: the registrant's own.
INFO = {"A-1": "s000000001", "A-2": "N/A"}
REGISTRANTS = [["A-1", "0000000001"], ["A-2", "0000000002"]]
# Each filing's as-of date as SEC writes it; A-2 states none.
REPORTED = {"A-1": "31-MAR-2026", "A-2": ""}


def reported_pairs(store, root, raw) -> list[list[str]]:
    """Each filing's accession number and as-of date (filings.yaml's `reported`)."""
    reading = cusip.read(store, root / "reported", "filings.yaml", raw, None)
    rows = [row for artifact in store.json(reading)["artifacts"] for part in artifact.get("partitions", [])
            for row in store.json(part["receipt"])["tables"]["reported"]]
    rows += [row for artifact in store.json(reading)["artifacts"] for row in artifact.get("tables", {}).get("reported", [])]
    return [[row["accession_number"], row["as_of"]] for row in rows if row["as_of"]]
def holding_rows(root: Path, with_cusip: list[str] = isin.WITH_CUSIP, currencies: dict[str, str] | None = None) -> list[dict]:
    store = Artifacts()
    root.mkdir(parents=True, exist_ok=True)
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as z:
        rows = [cusip.COLUMNS, *([*h, ""] for h in isin.HOLDINGS), with_cusip]
        if currencies is not None:  # a CURRENCY_CODE column, each holding's own
            rows = [[*r, "CURRENCY_CODE" if i == 0 else currencies.get(r[1], "")] for i, r in enumerate(rows)]
        z.writestr("FUND_REPORTED_HOLDING.tsv", "\n".join("\t".join(r) for r in rows) + "\n")
        z.writestr("SUBMISSION.tsv", "ACCESSION_NUMBER\tFILING_DATE\tREPORT_DATE\n"
                   + "".join(f"{a}\t{d}\t{REPORTED[a]}\n" for a, d in cusip.FILINGS.items()))
        z.writestr("FUND_REPORTED_INFO.tsv", "ACCESSION_NUMBER\tSERIES_ID\n"
                   + "".join(f"{a}\t{s}\n" for a, s in INFO.items()))
    raw = store.put_bytes((root / "capture.zip").as_uri(), body.getvalue())
    series = cusip.read(store, root / "series", "holding-series.yaml", raw, None)
    pairs = [[r["accession_number"], r["series_id"]] for a in store.json(series)["artifacts"]
             for part in a.get("partitions", []) for r in store.json(part["receipt"])["tables"]["series"]]
    assert pairs == [["A-1", "S000000001"]]  # "N/A" gives no pair: a lookup never holds an empty value
    holdings = cusip.read(store, root / "holding", "holding.yaml", raw, cusip.Q2, lookups={
        "isin": isin.PAIRS, "sedol": [], "loanx": [], "figi": [], "series": pairs, "registrant": REGISTRANTS,
        "filed": cusip.filed_pairs(store, root, raw), "as_of": reported_pairs(store, root, raw)})
    return [row for artifact in store.json(holdings)["artifacts"] for part in artifact.get("partitions", [])
            for row in store.json(part["receipt"])["tables"]["holding"]]


def test_each_holding_names_the_security_record_its_holdings_make(tmp_path):
    rows = {r["holding_id"]: r for r in holding_rows(tmp_path / "rows")}
    keys = {r["provenance"]["record_key"] for r in isin.prepared_records(tmp_path / "securities")}
    # Each row is keyed by its CUSIP, else its ISIN (ticket 138: no fold by FIGI):
    # ONE's ISIN-only holdings (4, 5) by ONE, 9 by the CUSIP filed with ONE.
    assert {h: r["security_key"] for h, r in rows.items()} == {
        "4": isin.ONE, "5": isin.ONE, "6": isin.TWO, "7": isin.TWO, "8": isin.NONE, "9": isin.CUSIP}
    assert {r["security_key"] for r in rows.values()} <= keys
    assert len(rows) == len(isin.HOLDINGS) + 1  # every filed holding is a row
    # One system of record (operator, 2026-10-28; ticket 143): no row copies a
    # master field; the Security's identifiers, its issuer's LEI and the facts
    # it repeats are in MDM, read through the row's Security.
    # The currency code stays: the unit of the row's own value (operator, 2026-10-28:
    # "Keep it on the row (Recommended)").
    assert "currency_code" in rows["4"]
    copies = {"cusip", "isin", "issuer_lei", "asset_cat", "issuer_type",
              "investment_country", "is_restricted_security", "derivative_cat"}
    assert all(not copies & set(r) for r in rows.values())


def test_a_holding_filed_with_the_not_available_text_as_its_cusip_takes_its_isin(tmp_path):
    """The text filers give for no CUSIP is no CUSIP, like all zeros: the holding's key is the next identifier it has, never that text."""
    placeholder = ["A-1", "9", "Example Corp", isin.OTHER, "Note", "N/A"]
    rows = {r["holding_id"]: r for r in holding_rows(tmp_path / "rows", with_cusip=placeholder)}
    records = {r["provenance"]["record_key"] for r in isin.prepared_records(tmp_path / "securities", with_cusip=placeholder)}
    assert rows["9"]["security_key"] == isin.ONE  # the ISIN filed for holding 9 (isin.PAIRS)
    assert "N/A" not in records and rows["9"]["security_key"] in records


def test_a_holding_filed_with_the_not_available_text_as_its_currency_has_none(tmp_path):
    """The text filers give for no currency is no currency code, like an empty one: the row holds none, never that text."""
    rows = {r["holding_id"]: r["currency_code"] for r in holding_rows(tmp_path / "rows", currencies={"4": "USD", "5": "N/A", "6": ""})}
    assert (rows["4"], rows["5"], rows["6"]) == ("USD", None, None)


def test_the_holder_is_the_series_else_the_registrant(tmp_path):
    rows = holding_rows(tmp_path / "rows")
    by_filing = {(r["accession_number"], r["series_id"], r["registrant_cik"], r["filed"], r["period"]) for r in rows}
    assert by_filing == {("A-1", "S000000001", "0000000001", "2026-06-05", cusip.Q2),
                         ("A-2", None, "0000000002", "2026-05-28", cusip.Q2)}


def test_each_holding_carries_the_date_its_filing_reports_at(tmp_path):
    """Ticket 79 (operator, 2026-10-22: "Don't we need a as of date for holdings"):
    a holding is true at its filing's REPORT_DATE, beside the filing date; a
    filing stating none gives none."""
    rows = holding_rows(tmp_path / "rows")
    assert {(r["accession_number"], r["as_of"], r["filed"]) for r in rows} == {
        ("A-1", "2026-03-31", "2026-06-05"), ("A-2", None, "2026-05-28")}


SECURITY, FUND, REGISTRANT = "sec.nport.security.v2", "sec.nport.fund.v1", "sec.nport.registrant.v2"


def bound(database, source_code: str, key: str) -> str | None:
    """The master a source key finds in the binding silver joins: `master_binding` is built from these stored records."""
    from bezalel.mastering.store import open_store
    store = open_store(database.application)
    try:
        return {(code, k): entity for code, k, _, entity in store.bindings()}.get((source_code, key))
    finally:
        store.rollback()
        store.close()


def held(database, link: dict, value: str) -> str | None:
    """The one canonical master of the link's kinds holding `value` as its identifier."""
    with database.application.connect() as conn:
        found = conn.execute(text(
            "SELECT DISTINCT m.canonical_id FROM mdm.golden_record_identifier i JOIN mdm.golden_record m "
            "ON m.entity_id = i.entity_id AND m.entity_type = ANY(:kinds) WHERE i.namespace = :namespace AND i.value = :value"),
            {"kinds": link["kinds"], "namespace": link["identifier"], "value": value}).scalars().all()
    return found[0] if len(found) == 1 else None


def master_of(database, row: dict, to_part: str) -> str | None:
    """The master a landed row finds through its link: by the identifier its master holds, or by the binding row of
    its source code and its own key."""
    link = next(l for l in files.load(FOLDER / "silver-holding.yaml")["links"] if l["to_part"] == to_part)
    key = None if row[link["source_key"]] is None else str(row[link["source_key"]])
    if link.get("identifier"):
        return None if key is None else held(database, link, key)
    return bound(database, link["source_code"], key)


def test_each_row_finds_its_holder_and_security_through_the_binding(database, tmp_path):
    """A row finds each master by its own keys in the binding built from the records each
    link's Dataset Contract staged; no holding record goes through the Merge Stage."""
    rows = holding_rows(tmp_path / "rows")
    masters.seed(database.application, [  # fixture masters stand in for each contract's records
        # The CUSIP's record carries ONE, filed with it; ONE's own record joins it by ONE.
        core.source(key=isin.CUSIP, source_code=SECURITY, kind="security", fields={},
                    identifiers={"cusip": isin.CUSIP, "isin": [isin.ONE]}),
        core.source(key=isin.ONE, source_code=SECURITY, kind="security", fields={},
                    identifiers={"isin": isin.ONE}),
        core.source(key="S000000001", source_code=FUND, kind="fund_structure", fields={},
                    identifiers={"sec_series_id": "S000000001"}),
        core.source(key="0000000001", source_code=REGISTRANT, kind="company", fields={},
                    identifiers={"cik": "0000000001"})],
                 cusip.policy_body())  # N-PORT's ISIN rule waits for its switch-on (ticket 138); on here, for the test only.
    with silver_database(database.admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        spec = spec_file(FOLDER / "silver-holding.yaml", None)
        assert silver.register(owner, spec, runtime_role=RUNTIME)["created"] is True
        sink = PostgresSink(runtime)
        assert land(sink, spec["table"], copy.deepcopy(rows))["inserted"] == len(rows)
        again = land(sink, spec["table"], copy.deepcopy(rows))  # the same delivery changes nothing
        assert (again["inserted"], again["changed"]) == (0, 0)
        with runtime.connect() as conn:
            landed = {r["holding_id"]: r for r in conn.execute(text("SELECT * FROM silver.nport_holding")).mappings()}
    security, fund = bound(database, SECURITY, isin.CUSIP), bound(database, FUND, "S000000001")
    registrant = bound(database, REGISTRANT, "0000000001")
    assert None not in (security, fund, registrant)
    # 4 and 5 (by ONE) and 9 (by the CUSIP) are one Security, found by each key; A-1's are the fund's.
    assert bound(database, SECURITY, isin.ONE) == security
    assert {h: master_of(database, landed[h], "security") for h in ("4", "5", "9")} == {"4": security, "5": security, "9": security}
    assert {master_of(database, r, "fund") for r in landed.values() if r["accession_number"] == "A-1"} == {fund}
    assert {master_of(database, r, "registrant") for r in landed.values() if r["accession_number"] == "A-1"} == {registrant}
    # A-2 names no series and its registrant is not mastered: no master, the row still lands.
    a2 = [r for r in landed.values() if r["accession_number"] == "A-2"]
    assert a2 and all(master_of(database, r, "fund") is None and master_of(database, r, "registrant") is None for r in a2)
    # The as-of date lands as a date: A-1 reports at 31 March, A-2 states none.
    assert {str(r["as_of"]) for r in landed.values() if r["accession_number"] == "A-1"} == {"2026-03-31"}
    assert all(r["as_of"] is None for r in a2)
    # TWO and NONE have no Security mastered here: empty, never another Security's id.
    assert master_of(database, landed["6"], "security") is None and master_of(database, landed["8"], "security") is None


def test_a_key_in_another_dataset_contract_finds_no_master(database, tmp_path):
    masters.seed(database.application, [core.source(key=isin.CUSIP, source_code=SECURITY, kind="security", fields={},
                                                    identifiers={"cusip": isin.CUSIP})])
    assert bound(database, SECURITY, isin.CUSIP) is not None
    assert bound(database, "sec.thirteenf.securities.v2", isin.CUSIP) is None


def test_the_holdings_land_through_their_own_silver_target_with_no_merge_before_them():
    """MDM and silver are two paths: the `silver` target lands the holdings and waits for no merge (a row whose
    master is not mastered yet keeps an empty id); `mastering` lands no holding."""
    targets = files.source("sec.nport.security")["bookkeeping"]["targets"]
    silver = {s["name"]: s for s in targets["silver"]["steps"]}
    mastering = {s["name"]: s for s in targets["mastering"]["steps"]}
    land = silver["land_holding"]
    assert land["operation"] == "silver.land" and land["requires"] == ["holding"]
    assert land["input"]["keys"] == {"table": "holding", "silver": spec_file(FOLDER / "silver-holding.yaml", None)["table"]}
    assert "merge" not in silver and "prepare" not in silver
    assert silver["processed"]["requires"] == ["land_holding"]  # the Change Journal records only what landed
    assert "land_holding" not in mastering and mastering["processed"]["requires"] == ["merge"]


def test_the_land_step_lands_every_holding_once_and_its_verifier_confirms(database, tmp_path, monkeypatch):
    import json

    from bezalel.workers import silver_land

    rows = holding_rows(tmp_path / "rows")

    class Store:
        def __init__(self):
            self.written = {}

        def put_bytes(self, uri, data):
            self.written[uri] = data
            return {"uri": uri, "sha256": "invented"}

        def verified(self, ref, **_):
            return self.written[ref["uri"]]

    envelope = {"checks": ["silver.landed"], "output": "memory://land/0.json",
                "keys": {"unit": "holdings-0", "table": "holding", "silver": "nport_holding"},
                "input": {"uri": "memory://rows/0.json", "sha256": "invented"}}
    monkeypatch.setattr(silver_land, "_artifacts", lambda e, a: iter([{"tables": {"holding": copy.deepcopy(rows)}}]))
    with silver_database(database.admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        assert silver.register(owner, spec_file(FOLDER / "silver-holding.yaml", None), runtime_role=RUNTIME)["created"]
        monkeypatch.setattr(silver_land, "engines", lambda: runtime)
        monkeypatch.setattr(runtime, "dispose", lambda: None)
        monkeypatch.setattr(database.application, "dispose", lambda: None)
        store = Store()
        out = silver_land.execute(envelope, store)
        receipt = json.loads(store.written[out["uri"]])
        assert receipt["rows"] == len(rows) == receipt["distinct_keys"]
        with runtime.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM silver.nport_holding")) == len(rows)
        silver_land.execute(envelope, Store())  # a retry changes nothing
        with runtime.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM silver.nport_holding")) == len(rows)
        candidate = {"uri": out["uri"], "sha256": "invented"}
        assert silver_land.check({**envelope, "candidate": candidate}, store) == ({"silver.landed": True}, [])


def test_a_landing_holds_one_piece_of_a_reading_at_a_time(monkeypatch):
    from bezalel.workers import silver_land, source_readings

    pieces = [{"tables": {"holding": [{"holding_id": str(n)}]}, "deferred": []} for n in range(3)]
    checked(monkeypatch, source_readings, "_index", lambda *a: ({"version": 2}, 0))
    monkeypatch.setattr(source_readings, "_partition_chunks", lambda *a, **k: (
        (0, piece, 0, None) for piece in pieces))
    assert list(silver_land._artifacts({"input": {}}, None)) == pieces


def test_every_figure_lands_as_filed_to_twelve_decimal_places():
    """Operator, 2026-11-08: "Scale 12, as filed". SEC's holdings file a percentage with up to 12 decimal
    places (3,863,454 of 5,347,869 holdings in one quarter have more than 10), and the writer never rounds."""
    from bezalel.silver_writer.tables import data_table

    table = data_table(spec_file(FOLDER / "silver-holding.yaml", None), "postgresql")
    for column in ("balance", "currency_value", "exchange_rate", "percentage"):
        figure = table.c[column].type.process_bind_param("0.000123456789", None)
        assert str(figure) == "0.000123456789", column
