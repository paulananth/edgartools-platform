"""The data quality questions are made from the stores' table and column names with the SQL that answers each, and the physical design
audit names the columns queries use with no index leading, narrow or floating numbers, and text that holds only numbers or dates."""

import sys
from pathlib import Path

import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "auto-ontology-product-query" / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "database-administration" / "scripts"))

import ask_questions  # noqa: E402
import physical_design_audit  # noqa: E402


def stores(tmp_path):
    engine = sa.create_engine("sqlite://")

    @sa.event.listens_for(engine, "connect")
    def attach(connection, _):
        for name in ("mdm", "silver"):
            connection.execute(f"ATTACH DATABASE '{tmp_path / name}.db' AS {name}")

    with engine.begin() as store:
        store.exec_driver_sql("CREATE TABLE mdm.company (company_id TEXT PRIMARY KEY, name TEXT)")
        store.exec_driver_sql("CREATE TABLE silver.fact (fact_id TEXT PRIMARY KEY, company_id TEXT, period TEXT, amount FLOAT, shares INTEGER,"
                              " lines BIGINT, extra JSON)")
        store.exec_driver_sql("CREATE INDEX silver.fact_company ON fact (company_id)")
        store.exec_driver_sql("CREATE TABLE silver.skipped_table (skipped_id TEXT PRIMARY KEY)")
        store.exec_driver_sql("INSERT INTO mdm.company VALUES ('c1', 'One'), ('c2', NULL), ('c3', '')")
        store.exec_driver_sql("INSERT INTO silver.fact VALUES ('f1', 'c1', '2026-03-31', 1.5, 3, 4, '{}'), ('f2', 'c9', '2026-06-30', NULL, 1, 2, '{}')")
        store.exec_driver_sql("CREATE TABLE silver.price (price_id TEXT PRIMARY KEY, amount TEXT, \"row\" BIGINT)")
        store.exec_driver_sql("INSERT INTO silver.price VALUES ('p1', '100', 1), ('p2', '100.50', NULL)")
    return engine


def test_questions_are_made_a_table_at_a_time_and_each_sql_answers_its_question(tmp_path):
    engine = stores(tmp_path)

    made = ask_questions.probes(engine, ["mdm", "silver"], skip=["skipped"])

    assert [each["view"] for each in made[:2]] == ["mdm.company", "silver.fact"]
    assert {each["kind"] for each in made[:2]} == {"rows"}
    asked = {each["question"]: each["sql"] for each in made}
    with engine.connect() as store:
        def answer(question):
            return store.exec_driver_sql(asked[question]).scalar()

        assert answer("How many rows does the fact table in silver hold?") == 2
        assert answer('In how many rows of the company table in mdm is the column "name" empty?') == 2  # none, and empty text
        assert answer('How many different values does the column "period" of the fact table in silver hold?') == 2
        assert answer('In how many rows of the price table in silver is the column "row" empty?') == 1  # not "have no row"
        assert answer('How many different values does the column "row" of the price table in silver hold?') == 1
    assert not any("extra" in question or "skipped" in question for question in asked)


def test_each_join_of_the_model_is_asked_from_both_sides(tmp_path):
    engine = stores(tmp_path)

    made = ask_questions.join_probes(engine, [(("silver", "fact"), ("silver", "price"), "price_id")])
    with engine.begin() as store:
        store.exec_driver_sql("ALTER TABLE silver.fact ADD COLUMN price_id TEXT")
        store.exec_driver_sql("UPDATE silver.fact SET price_id = 'p9' WHERE fact_id = 'f1'")
    asked = {each["kind"]: (each["question"], each["sql"]) for each in made}
    assert 'no row of the price table in silver' in asked["no parent"][0]
    assert 'have no row in the fact table in silver' in asked["no child"][0]
    with engine.connect() as store:
        assert store.exec_driver_sql(asked["no parent"][1]).scalar() == 1  # f1 names a price that is not there; f2 names none
        assert store.exec_driver_sql(asked["no child"][1]).scalar() == 2  # neither price has a fact


def test_a_foreign_key_is_asked_and_empty_text_is_not_a_value(tmp_path):
    engine = stores(tmp_path)
    with engine.begin() as store:
        store.exec_driver_sql("CREATE TABLE silver.quote (quote_id TEXT PRIMARY KEY, price_id TEXT REFERENCES price (price_id))")
        store.exec_driver_sql("INSERT INTO silver.quote VALUES ('q1', 'p1'), ('q2', 'p9'), ('q3', ''), ('q4', NULL)")

    made = ask_questions.probes(engine, ["silver"]) + ask_questions.join_probes(engine, [(("silver", "quote"), ("silver", "price"), "price_id")])

    asked = [each["sql"] for each in made if each["kind"] == "no parent"]
    assert len(asked) == 2  # the declared key, and the model's join
    with engine.connect() as store:
        assert [store.exec_driver_sql(sql).scalar() for sql in asked] == [1, 1]  # q2 alone: q3 and q4 name no price


def test_a_query_names_the_columns_it_filters_joins_groups_and_sorts_on():
    held = {("silver", "fact"): {"fact_id": 1, "company_id": 1, "period": 1, "amount": 1},
            ("mdm", "company"): {"company_id": 1, "name": 1}}
    sql = ("SELECT c.name, SUM(f.amount) FROM silver.fact f JOIN mdm.company AS c ON c.company_id = f.company_id "
           "WHERE f.period = '2026-03-31' GROUP BY c.name ORDER BY 2 DESC LIMIT 10")

    used = physical_design_audit.columns_used(sql, held)
    bare = physical_design_audit.columns_used("SELECT 1 FROM silver.fact JOIN mdm.company ON COMPANY_ID = 1 WHERE PERIOD = '2026'", held)

    assert bare == {("silver", "fact", "period")}
    assert used == {("mdm", "company", "company_id"), ("silver", "fact", "company_id"), ("silver", "fact", "period"), ("mdm", "company", "name")}


def test_the_audit_names_unindexed_columns_and_wrong_types_and_leaves_identifiers_alone(tmp_path):
    engine = stores(tmp_path)
    answers = [{"kind": None, "answer": {"sql": "SELECT COUNT(*) FROM silver.fact f WHERE f.period = '2026-03-31' AND f.company_id = 'c1'"},
                "query_seconds": 0.5},
               {"kind": "empty", "answer": {"sql": "SELECT COUNT(*) FROM silver.fact WHERE amount IS NULL"}, "query_seconds": 9.0}]

    found = physical_design_audit.review(engine, ["mdm", "silver"], answers)

    assert found["unindexed"] == [{"column": "silver.fact.period", "queries": 1, "slowest_seconds": 0.5}]
    assert {(each["column"], each["finding"].split(",")[0]) for each in found["storage"]} == {
        ("silver.fact.period", "every sampled value is a date"),
        ("silver.fact.amount", "a fraction held in floating point (FLOAT)"),
        ("silver.fact.shares", "a whole number held as INTEGER"),
        ("silver.price.amount", "every sampled value is a decimal"),
    }
    assert found["no_foreign_key"] == ["mdm.company", "silver.fact", "silver.price", "silver.skipped_table"]
