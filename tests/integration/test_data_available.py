"""The availability check: held, empty, not found or not read. Invented wards and beds."""
import importlib.util
import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("data_available", ROOT / "skills/data-availability/scripts/data_available.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


@pytest.fixture
def ward(postgres):
    admin, _ = postgres
    schema = f"ward_{uuid4().hex[:10]}"
    with admin.begin() as made:
        made.execute(text(f"CREATE SCHEMA {schema}"))
        made.execute(text(f"CREATE TABLE {schema}.ward (ward_name text, night_phone text)"))
        made.execute(text(f"CREATE TABLE {schema}.bed (ward_name text)"))
        made.execute(text(f"COMMENT ON TABLE {schema}.ward IS 'A ward, its phone and its surgeons'"))
        made.execute(text(f"INSERT INTO {schema}.ward VALUES ('a', NULL), ('b', NULL)"))
    try:
        yield admin, schema
    finally:
        with admin.begin() as made:
            made.execute(text(f"DROP SCHEMA {schema} CASCADE"))


def found(ward, *words, **options):
    engine, schema = ward
    return {(item["table"], item["column"]): item for item in check.available(engine, [schema], words, **options)}


def test_a_table_with_rows_is_held_and_one_without_is_empty(ward):
    assert found(ward, "bed")[("bed", None)]["held"] is False
    assert found(ward, "ward")[("ward", None)]["held"] is True


def test_an_empty_column_shows_beside_the_table_whose_definition_matches(ward):
    matches = found(ward, "phone", count=True)
    assert matches[("ward", None)]["held"] is True
    column = matches[("ward", "night_phone")]
    assert (column["held"], column["rows"], column["filled"]) == (False, 2, 0)


def test_a_definition_finds_what_no_name_holds(ward):
    assert found(ward, "surgeon").keys() == {("ward", None)}


def test_words_match_the_start_of_words_and_a_name_spelled_with_underscores(ward):
    assert found(ward, "night phone").keys() == {("ward", "night_phone")}
    assert found(ward, "urgeon") == {}


def test_the_command_tells_not_held_from_not_read(ward, monkeypatch, tmp_path, capsys):
    engine, schema = ward
    sources = tmp_path / "sources.json"
    sources.write_text(json.dumps({"sources": [{"stores": [schema]}]}))
    monkeypatch.setenv("DATA_URL", engine.url.render_as_string(hide_password=False))
    assert check.main(["ward", "--sources", str(sources)]) == 0
    assert check.main(["bed", "--sources", str(sources)]) == 1
    sources.write_text(json.dumps({"sources": [{"stores": [schema, "never_made"]}]}))
    assert check.main(["bed", "--sources", str(sources)]) == 2
    assert check.main(["bed", "--sources", str(tmp_path / "absent.json")]) == 2


def test_a_store_that_cannot_be_reached_prints_no_address(monkeypatch, tmp_path, capsys):
    sources = tmp_path / "sources.json"
    sources.write_text('{"sources": [{"stores": ["ward"]}]}')
    monkeypatch.setenv("DATA_URL", "postgresql://someone:hidden@no-such-host.invalid/store")
    assert check.main(["ward", "--sources", str(sources)]) == 2
    printed = capsys.readouterr()
    assert "hidden" not in printed.out + printed.err
    assert "no-such-host" not in printed.out + printed.err
