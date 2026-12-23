"""Run configured Gold views over invented mastered and Silver rows."""

import json
import re
import sqlite3

import pytest

from bezalel.gold import views

def body(entity, kind, name, canonical=None, status="active", listings=()):
    return json.dumps({"entity_id": entity, "canonical_id": canonical or entity, "kind": kind, "status": status,
                       "fields": {"name": {"value": name}}, "details": {"listings": [dict(l) for l in listings]}})


def redact(text, pattern, mask):
    """SQLite's stand-in for the warehouse's regular-expression replace: each whole token the pattern matches is masked."""
    if text is None:
        return None
    return re.sub(rf"(?<![0-9A-Za-z])(?:{pattern})(?![0-9A-Za-z])", mask, text)


@pytest.fixture()
def db():
    conn = sqlite3.connect(":memory:")
    conn.create_function("redact", 3, redact)
    conn.executescript("""
        create table golden_record (entity_id text, canonical_id text, entity_type text, status text, body text);
        create table golden_record_identifier (namespace text, value text, entity_id text);
        create table thirteenf_filing (accession_number text, cik text, form text, filing_date text, report_date text,
                                       primary_document text);
        create table thirteenf_holding (accession_number text, holding_index integer, cusip text, shares_held real,
                                        share_type text, market_value real, put_call text, discretion_type text,
                                        voting_auth_sole real, voting_auth_shared real, voting_auth_none real);
        create table master_binding (source_code text, source_key text, entity_type text, master_id text);
        create table held_back_identifier (namespace text, value text, source_code text, reason text, probable_entity_type text);
    """)
    published(conn)
    masters = [("c1", body("c1", "company", "Alpha Capital")), ("c2", body("c2", "company", "Beta Partners")),
               ("c3", body("c3", "company", "Alpha Cap Old", canonical="c1", status="alias")),
               ("c4", body("c4", "company", "Delta Fund")),
               ("s1", body("s1", "security", "Alpha Common")), ("s2", body("s2", "security", "Beta Notes"))]
    conn.executemany("insert into golden_record values (?, ?, ?, ?, ?)",  # the columns, and the body that holds the name
                     [(e, b["canonical_id"], b["kind"], b["status"], json.dumps({"fields": b["fields"], "details": b["details"]})) for e, b in
                      ((e, json.loads(text)) for e, text in masters)])
    conn.executemany("insert into golden_record_identifier values (?, ?, ?)",
                     [("cik", "0000000001", "c1"), ("cik", "0000000002", "c2"), ("cik", "0000000003", "c3"),
                      ("cusip", "AAA111", "s1")])
    conn.executemany("insert into thirteenf_filing values (?,?,?,?,?,?)", [
        ("f1", "0000000001", "13F-HR", "2026-02-10", "2025-12-31", "a.xml"),
        ("f2", "0000000001", "13F-HR", "2026-02-11", "2025-12-31", "b.xml"),  # a joint filing: two managers
        ("f2", "0000000002", "13F-HR", "2026-02-11", "2025-12-31", "b.xml"),
        ("f3", "0000000009", "13F-NT", "2026-02-12", "2025-12-31", "c.xml"),   # a manager that was never mastered
        ("f4", "0000000003", "13F-HR", "2026-02-13", "2025-12-31", "d.xml")])  # held by a master that merged away
    conn.executemany("insert into thirteenf_holding values (?,?,?,?,?,?,?,?,?,?,?)", [
        ("f1", 1, "AAA111", 100, "SH", 1000.5, None, "SOLE", 100, 0, 0),
        ("f1", 2, "BBB222", 50, "SH", 250.25, None, "SOLE", 50, 0, 0),
        ("f2", 1, "AAA111", 10, "SH", 99.0, "Call", "SOLE", 10, 0, 0),
        ("f3", 1, "ZZZ999", 5, "PRN", 5.0, None, "SOLE", 5, 0, 0),   # no master security
        ("f4", 1, "AAA111", 7, "SH", 70.0, None, "SOLE", 7, 0, 0)])
    conn.executemany("insert into master_binding values (?,?,?,?)", [
        ("sec.thirteenf.securities.v2", "AAA111", "security", "s1"),
        ("sec.thirteenf.securities.v2", "BBB222", "security", "s2")])
    for statement in views.render(dialect="sqlite", qualify=False).values():
        conn.execute(statement)
    try:
        yield conn
    finally:
        conn.close()


def rows(conn, sql):
    return conn.execute(sql).fetchall()


def code(code_set, code, crosswalk=(), parent_code=None, level=None):
    return {"code_set": code_set, "code": code,   # a crosswalk entry as RDM publishes it
            "crosswalk": json.dumps([dict(zip(("to_set", "to_version", "to_code", "match_type"), c)) for c in crosswalk]),
            "parent_code": parent_code, "level": level}


def published(conn):
    """The two published code sets a ticker's venue reads, each at the version its Gold view selects."""
    config = views.load()
    sets = {i["code_set"]: i for i in config["objects"] if i["kind"] == "code_set"}
    columns = config["code_sets"]["columns"]
    conn.execute(f"create table published_code (code_set text, {', '.join(columns)})")
    for row in (code("sec-cover-exchange", "NASDAQ CAPITAL MARKET", [("another-set", "1", "XNSE", "exact"),
                                                                     ("iso-10383-mic", "1", "XNCM", "exact")]),
                code("sec-cover-exchange", "NASDAQ GLOBAL SELECT MARKET", [("iso-10383-mic", "1", "XNGS", "exact")]),
                code("sec-cover-exchange", "NYSE", [("iso-10383-mic", "1", "XNYS", "exact")]),
                code("iso-10383-mic", "XNAS", level="Operating MIC"),
                code("iso-10383-mic", "XNYS", level="Operating MIC"),
                code("iso-10383-mic", "XNCM", parent_code="XNAS", level="Market segment MIC"),
                code("iso-10383-mic", "XNGS", parent_code="XNAS", level="Market segment MIC"),
                code("iso-10383-mic", "XNSE", level="Operating MIC")):
        row["version"] = sets[row["code_set"]]["version"]
        conn.execute(f"insert into published_code ({', '.join(row)}) values ({', '.join('?' * len(row))})", list(row.values()))


def test_the_published_fact_retains_its_grain_and_resolves_master_links(db):
    assert rows(db, """
        select accession_number, holding_index, manager_key, held_key, market_value
        from fact_thirteenf_holding order by accession_number, holding_index
    """) == [
        ("f1", 1, "c1", "s1", 1000.5),
        ("f1", 2, "c1", "s2", 250.25),
        ("f2", 1, "not-applicable", "s1", 99.0),
        ("f3", 1, "unknown", "unknown", 5.0),
        ("f4", 1, "c1", "s1", 70.0),
    ]



def test_gold_publishes_canonical_dimensions_and_dates(db):
    assert rows(db, "select entity_id from dim_company order by 1") == [
        ("c1",), ("c2",), ("c4",), ("not-applicable",), ("unknown",),
    ]
    assert rows(db, "select business_date, recorded_date from fact_thirteenf_holding where accession_number = 'f2'") == [
        ("2025-12-31", "2026-02-11"),
    ]


def test_gold_reports_an_unresolved_link_until_the_value_has_a_master(db):
    check = views.quality_tests(dialect="sqlite", qualify=False)["thirteenf_filing_cik_resolves"]
    assert rows(db, check) == [(5, 4)]
    db.execute("insert into golden_record_identifier values ('cik', '0000000009', 'c4')")
    assert rows(db, check) == []


def test_gold_masks_security_identifiers_in_facts_and_dimensions(db):
    db.execute("alter table master_binding add column loaded_at text")
    db.execute("insert into master_binding values ('sec.company.v1', '0000000001', 'company', 'c1', null)")
    assert rows(db, "select distinct cusip from fact_thirteenf_holding") == [("*********",)]
    assert rows(db, "select cusip from dim_security where entity_id = 's1'") == [("*********",)]
    assert rows(db, "select distinct source_key from fact_master_binding where entity_type = 'security'") == [("*********",)]
    assert rows(db, "select source_key from fact_master_binding where entity_type = 'company'") == [("0000000001",)]
