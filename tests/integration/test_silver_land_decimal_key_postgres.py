"""The `silver.land` verifier finds a decimal key landed, whatever number of places the extract wrote it with.
Every name and number here is invented."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from bezalel.silver_writer import database as silver
from bezalel.workers import silver_land
from tests.integration.test_silver_land_worker_postgres import Artifacts
from tests.integration.test_silver_writer_postgres import RUNTIME, silver_database
from tests.support.silver_spec import a_spec

ENVELOPE = {"checks": ["silver.landed"], "output": "memory://land/0.json",
            "keys": {"unit": "prices-0", "table": "price_point", "silver": "price_point"},
            "input": {"uri": "memory://prices/0.json", "sha256": "invented"}}


def price(amount):
    return {"visit_id": 1, "amount": amount, "member_id": None, "visited_on": "2026-01-02", "tags": None}


@pytest.fixture
def landed(database, monkeypatch):
    base = a_spec()
    columns = [{**c, "nullable": False} if c["name"] == "amount" else c for c in base["columns"]]
    spec = a_spec(table="price_point", columns=columns, key=["visit_id", "amount"], links=[], holds_no_master=True,
                  partition=["visited_on"], time={"as_of": None, "as_at": "loaded_at", "event_time": "visited_on"})
    with silver_database(database.admin) as (owner, runtime):
        silver.init(owner, runtime_role=RUNTIME)
        silver.register(owner, spec, runtime_role=RUNTIME)
        monkeypatch.setattr(silver_land, "engines", lambda: runtime)
        monkeypatch.setattr(runtime, "dispose", lambda: None)
        monkeypatch.setattr(database.application, "dispose", lambda: None)
        yield runtime


@pytest.mark.parametrize("written", ["1234.5", "1234.50", "1234.500", "0001234.5", "-0", "0.00"])
def test_a_decimal_key_is_found_whatever_places_the_extract_wrote(landed, monkeypatch, written):
    monkeypatch.setattr(silver_land, "_artifacts", lambda envelope, artifacts: iter([{"tables": {"price_point": [price(written)]}}]))
    store = Artifacts()
    out = silver_land.execute(ENVELOPE, store)
    with landed.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM silver.price_point")).scalar() == 1
    assert silver_land.check({**ENVELOPE, "candidate": {"uri": out["uri"], "sha256": "invented"}}, store) == (
        {"silver.landed": True}, [])


def test_a_decimal_key_that_is_gone_is_still_refused(landed, monkeypatch):
    monkeypatch.setattr(silver_land, "_artifacts", lambda envelope, artifacts: iter([{"tables": {"price_point": [price("1234.5")]}}]))
    store = Artifacts()
    out = silver_land.execute(ENVELOPE, store)
    with landed.begin() as conn:
        conn.execute(text("DELETE FROM silver.price_point"))
    with pytest.raises(ValueError, match="lacks keys"):
        silver_land.check({**ENVELOPE, "candidate": {"uri": out["uri"], "sha256": "invented"}}, store)
