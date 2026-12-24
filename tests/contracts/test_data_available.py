"""The availability check: held, empty or not found. Invented wards and beds."""
import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("data_available", ROOT / "skills/data-availability/scripts/data_available.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


@pytest.fixture
def engine(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'store.db'}")
    with engine.begin() as made:
        made.exec_driver_sql("CREATE TABLE ward (ward TEXT, ward_phone TEXT)")
        made.exec_driver_sql("CREATE TABLE bed (ward TEXT)")
        made.exec_driver_sql("INSERT INTO ward VALUES ('a', NULL), ('b', NULL)")
    return engine


def found(engine, *words, **options):
    return {(item["table"], item["column"]): item for item in check.available(engine, ["main"], words, **options)}


def test_a_table_with_rows_is_held_and_one_without_is_empty(engine):
    assert found(engine, "ward")[("ward", None)]["held"] is True
    assert found(engine, "bed")[("bed", None)]["held"] is False


def test_a_column_no_row_fills_is_empty_though_its_table_has_rows(engine):
    item = found(engine, "phone", count=True)[("ward", "ward_phone")]
    assert (item["held"], item["rows"], item["filled"]) == (False, 2, 0)


def test_every_word_must_match(engine):
    assert found(engine, "ward", "phone").keys() == {("ward", "ward_phone")}
    assert found(engine, "surgeon") == {}


def test_a_store_that_cannot_be_read_exits_2_and_prints_no_address(monkeypatch, tmp_path, capsys):
    sources = tmp_path / "sources.json"
    sources.write_text('{"sources": [{"stores": ["main"]}]}')
    monkeypatch.setenv("DATA_URL", "nosuchdriver://someone:hidden@nowhere/store")
    assert check.main(["ward", "--sources", str(sources)]) == 2
    assert "hidden" not in capsys.readouterr().err
