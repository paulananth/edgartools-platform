"""Each domain's semantic view is drafted from the rules; invented columns on empty tables, no database service."""
import copy
import sqlite3

import pytest

from bezalel.gold import semantic, views
from bezalel.rules import files, inventory


@pytest.fixture(scope="module")
def rules():
    datasets = inventory.build()["datasets"]
    return (views.load(), {table["name"]: table for dataset in datasets for table in dataset["tables"]},
            {table for dataset in datasets for table in (dataset["certified"] or {}).get("tables", [])})


@pytest.fixture(scope="module")
def gold_columns():
    """{Gold view: the columns it really has}: the rendered views over empty tables of the specs' columns."""
    config, conn = views.load(), sqlite3.connect(":memory:")
    conn.create_function("redact", 3, lambda text, pattern, mask: text)
    tables = {"mastering_master": ["entity_id", "canonical_id", "kind", "status", "body"], "mastering_identifier": ["namespace", "value", "entity_id"],
              "master_binding": ["source_code", "source_key", "kind", "master_id"], "published_code": ["code_set", *config["code_sets"]["columns"]]}
    exposure = files.combined(files.ROOT.parent / "destination" / config["silver_facts"]["exposure"])["tables"]
    for entry in exposure:
        if entry["layer"] == "silver":
            held = [column["name"] for column in files.load(files.ROOT.parent / entry["requirement"])["columns"]]
            tables[entry["table"]] = [*held, *({"loaded_at"} - set(held))]  # the silver writer gives every table `loaded_at`
    for table, columns in tables.items():
        conn.execute(f"create table {table} ({', '.join(f'{chr(34)}{column}{chr(34)}' for column in columns)})")
    rendered = views.render(dialect="sqlite", qualify=False)
    for statement in rendered.values():
        conn.execute(statement)
    return lambda name: {each[0] for each in conn.execute(f"select * from {name} limit 0").description}


def expressions(dataset):
    return {field["expression"]["dialects"][0]["expression"].strip('"').lower() for field in dataset["fields"]}


def test_every_declared_view_reads_only_columns_its_gold_views_have(gold_columns):
    drafts = semantic.drafts()
    assert len(drafts) > 1
    for name, view in drafts.items():
        held = {dataset["name"]: {field["name"] for field in dataset["fields"]} for dataset in view["datasets"]}
        for dataset in view["datasets"]:
            gold_view = dataset["source"].lower().split(".")[-1]
            assert expressions(dataset) <= gold_columns(gold_view), (name, gold_view)
            assert set(dataset["primary_key"]) <= held[dataset["name"]], (name, gold_view)
        for link in view["relationships"]:
            assert set(link["from_columns"]) <= held[link["from"]] and set(link["to_columns"]) <= held[link["to"]], (name, link["name"])


def test_no_view_joins_two_facts_and_every_join_ends_at_a_primary_key():
    for name, view in semantic.drafts().items():
        facts = {dataset["name"] for dataset in view["datasets"] if ".fact_" in dataset["source"].lower()}
        keys = {dataset["name"]: dataset["primary_key"] for dataset in view["datasets"]}
        for link in view["relationships"]:
            assert link["from"] in facts and link["to"] not in facts and link["to_columns"] == keys[link["to"]], (name, link["name"])


def test_a_master_two_domains_use_is_in_both():
    holding = [name for name, view in semantic.drafts().items() if any(".dim_company" in each["source"].lower() for each in view["datasets"])]
    assert {"company_fundamentals", "institutional_holdings"} <= set(holding)


def draft(rules, facts, metrics=None, codes=(), certified=None):
    config, tables, signed = rules
    config = copy.deepcopy(config)
    config["semantic_views"] = {"trial": {"description": "d", "instructions": "i", "questions": ["q?"], "facts": facts, "codes": list(codes),
                                          "metrics": metrics or {"rows": {"description": "m", "expression": "COUNT(DISTINCT adv_custody.filing_id)"}}}}
    return semantic.draft("trial", config, tables, signed if certified is None else certified)


def test_one_master_in_two_roles_is_two_tables_and_an_amount_is_no_dimension(rules):
    view = draft(rules, {"fact_adv_custody": ["related_person", "assets_held_dollars"]})
    assert {(each["from_columns"][0], each["to"]) for each in view["relationships"]} == {("adviser_key", "adviser_company"), ("custodian_key", "custodian_company")}
    custody = {field["name"]: field for field in view["datasets"][0]["fields"]}
    assert "dimension" not in custody["assets_held_dollars"] and custody["related_person"]["dimension"] == {"is_time": False}


@pytest.mark.parametrize("facts, more, reason", [
    ({"fact_adv_custody": []}, {"certified": set()}, "not Certified"),
    ({"fact_thirteenf_holding": ["cusip"]}, {}, "never shown"),
    ({"fact_ncen_registrant": ["phone"]}, {}, "never shown"),
    ({"fact_adv_custody": ["no_such"]}, {}, "no column"),
    ({"dim_company": []}, {}, "no Gold fact"),
    ({"fact_adv_custody": []}, {"metrics": {"m": {"description": "m", "expression": "SUM(assets_held_dollars)"}}}, "names a column by its table"),
    ({"fact_adv_custody": []}, {"metrics": {"m": {"description": "m", "expression": "SUM(adv_custody.assets_held_dollars)"}}}, "names a column by its table"),
    ({"fact_adv_custody": ["related_person"]}, {"metrics": {"m": {"description": "m", "expression": "SUM(adv_custody.related_person)"}}}, "no number"),
    ({"fact_adv_custody": ["related_person"]}, {"codes": [{"table": "adv_custody", "column": "related_person", "code_set": "no-such"}]}, "no code set"),
])
def test_a_declaration_that_cannot_hold_is_refused(rules, facts, more, reason):
    with pytest.raises(semantic.Refused, match=reason):
        draft(rules, facts, **more)
