"""The gap audit: what it counts as missing, and when AutoOntology's answer agrees. Invented wards and beds."""
import importlib.util
import json
from pathlib import Path

import pytest
import sqlalchemy as sa

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("data_gaps", ROOT / "skills/data-gap-audit/scripts/data_gaps.py")
gaps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gaps)


@pytest.fixture
def count(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'store.db'}")
    with engine.begin() as made:
        made.exec_driver_sql("CREATE TABLE ward (ward TEXT, opened DATE, noted DATE, phone TEXT)")
        made.exec_driver_sql("CREATE TABLE bed (ward TEXT)")
        for row in (("a", "2026-01-01", "2026-01-02"), ("b", "2026-01-03", "2026-01-03"), ("c", "2026-02-09", "2026-01-04"), ("d", None, "2026-01-04")):
            made.exec_driver_sql("INSERT INTO ward (ward, opened, noted) VALUES (?, ?, ?)", row)
        made.exec_driver_sql("INSERT INTO bed VALUES ('a'), ('a'), ('b')")

    def counted(statement):
        with engine.connect() as store:
            return tuple(store.execute(statement).one())
    return counted


def test_a_parent_is_counted_once_however_many_details_it_has(count):
    assert count(gaps.detail_of(None, "bed", "ward", "ward")) == (4, 2)


def test_a_date_after_the_day_it_was_recorded_is_a_gap_and_a_missing_date_is_not(count):
    assert count(gaps.order_of(None, "ward", "opened", "noted")) == (3, 2)


def test_a_column_nothing_fills_is_named_and_a_filled_one_is_not(count):
    [found] = gaps.row_gaps(None, "ward", ["ward", "opened", "phone"], count(gaps.rows_of(None, "ward", ["ward", "opened", "phone"])))
    assert (found["kind"], found["name"]) == ("empty columns", "ward: phone")
    assert gaps.row_gaps(None, "ward", ["ward"], (4, 4)) == []
    assert gaps.row_gaps(None, "ward", ["ward"], (0, 0))[0]["kind"] == "empty table"


@pytest.mark.parametrize(("counted", "share", "expected"), [((4, 4), 1, None), ((4, 3), 1, False), ((4, 3), "0.5", True), ((4, 1), "0.5", False),
                                                          ((100, 99), "0.99", True), ((10, 7), "0.7", True)])
def test_a_gap_says_whether_the_rules_allow_its_share(counted, share, expected):
    found = gaps.gap("no master", "bed.ward", "How many?", counted, share)
    assert (found and found["within_declared_share"]) is expected


def test_a_folder_one_place_lacks_and_a_pattern_no_place_holds_are_named():
    held = {"here": {"ward/daily-*": ["ward/daily-1"], "bed/*": []}, "there": {"ward/daily-*": ["ward/daily-1", "ward/daily-2"], "bed/*": []}}
    found = gaps.folder_gaps({"ward/daily-*": {"nurse", "doctor"}, "bed/*": {"porter"}}, held)
    assert found == [{"kind": "no captured folder", "name": "bed/* (porter)", "missing": 1},
                     {"kind": "folder not in every place", "name": "here lacks ward", "missing": 1, "folders": ["daily-2"]}]


def test_a_folder_counts_only_with_its_receipts_whether_named_or_matched(tmp_path):
    folders = gaps.loaded("data-operations/scripts/capture_folders.py")
    for name in ("daily-1", "daily-2"):
        (tmp_path / "ward" / name).mkdir(parents=True)
    (tmp_path / "ward/daily-1" / folders.RECEIPTS).write_text("{}")
    assert [gaps.complete(folders, tmp_path, named) for named in ("ward/daily-1", "ward/daily-2", "ward/daily-3", "ward/*")] == [["ward/daily-1"], [], [], ["ward/daily-1"]]


def test_an_input_no_subpipeline_takes_is_named():
    declared = {"nurse": {"day": {}, "night": {}}, "doctor": {"day": {}, "night": {}}, "porter": {"day": {}}, "cook": {"day": {}}}
    jobs = [{"source": "nurse", "input": "day"}, {"source": "doctor"}, {"source": "porter", "input": ["day"]}, {"source": "clerk", "input": "day"}]
    assert [each["name"] for each in gaps.unread_inputs(declared, jobs)] == ["cook: day", "nurse: night"]


def test_every_source_that_reads_a_folder_is_kept():
    declared = {"nurse": {"a": {"folder": "ward/one"}}, "doctor": {"a": {"folder": "ward/one"}, "b": {"folders": "ward/daily-*"}}}
    assert gaps.readers(declared) == {"ward/one": {"nurse", "doctor"}, "ward/daily-*": {"doctor"}}


@pytest.mark.parametrize(("answer", "expected"), [('[{"missing":3,"total":12}]', True), ('[{"share":25.0}]', True), ('[{"missing":13}]', False), ("", False),
                                                   ('[{"with_detail":9}]', False), ('[{"missing":9,"total":12}]', False), ('[{"ward3":5}]', False), ("The count is 3.", True), ("The count is +3.", True), ('[{"ward-3":5}]', False), ('[{"share":1e-03}]', False)])
def test_autoontology_agrees_only_by_the_count_or_its_share(answer, expected):
    assert gaps.agrees(answer, {"rows": 12, "missing": 3}) is expected


def test_an_answer_is_its_last_event_with_sql_and_a_difference_keeps_the_sql():
    event = "data:" + json.dumps({"steps": [{"sql_code": "SELECT 1", "sql_response_from_db": [{"n": 5}]}]})
    site = type("Site", (), {"call": lambda self, *each, timeout: f"data:{{}}\n{event}\ndata: [DONE]"})()
    finding = {"question": "How many?", "rows": 12, "missing": 3}
    assert gaps.asked(site, finding, OSError) == finding | {"autoontology": "differs", "sql": "SELECT 1"}
    silent = type("Site", (), {"call": lambda self, *each, timeout: "data: [DONE]"})()
    assert gaps.asked(silent, finding, OSError)["autoontology"] == "no answer"

    def broken(self, *each, timeout):
        raise OSError
    assert gaps.asked(type("Site", (), {"call": broken})(), finding, OSError)["autoontology"] == "no answer"


def test_a_question_the_store_refuses_is_reported_and_not_left_out(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'none.db'}")
    assert gaps.counted(engine, ("ward", gaps.rows_of(None, "ward", ["ward"]), lambda counts: [])) == [{"kind": "not measured", "name": "ward (OperationalError)", "missing": 0}]


@pytest.mark.parametrize(("business", "expected"), [("opened", True), ("year", False), ("noted", False), (None, False)])
def test_only_two_dates_are_put_in_order(business, expected):
    types = {"opened": "DATE", "noted": "TIMESTAMPTZ", "year": "BIGINT"}
    assert gaps.ordered(types, {"business": business, "recorded": "noted"}) is expected


@pytest.mark.parametrize(("given", "lacking"), [({}, "Set DATA_URL and AUTO_ONTOLOGY_TOKEN first"), ({"DATA_URL": "sqlite:///ward"}, "Set AUTO_ONTOLOGY_TOKEN first")])
def test_a_login_not_given_stops_the_audit_and_none_is_assumed(monkeypatch, given, lacking):
    for name in ("DATA_URL", "AUTO_ONTOLOGY_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    for name, value in given.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit) as stopped:
        gaps.main(["--ask", "http://ward.invalid"])
    assert stopped.value.code == lacking


def test_a_gold_link_count_reads_each_layer_from_the_store_schema_of_its_name(tmp_path):
    from bezalel.gold import views
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'silver.db'}")
    with engine.begin() as made:
        for schema in ("mdm", "silver"):
            made.exec_driver_sql(f"ATTACH DATABASE '{tmp_path / schema}.db' AS {schema}")
    config = {"mirror": {"database": "ELSEWHERE", "schemas": {"silver": "S", "mdm": "M"}}, "objects": [], "members": {"unknown": "u", "not_applicable": "n"}}
    context = gaps.OnTheStore(views.Context(config, "sqlite", False, False), "silver")
    assert (context.mirror("silver.ward"), context.mirror("mdm.mastering_master")) == ('"silver"."ward"', '"mdm"."mastering_master"')


def test_a_declared_join_no_one_column_measures_is_named_with_why():
    pairs = [("bed", "ward", ["ward"]), ("cot", "ward", ["ward", "floor"])]
    found = [("ward", None, 3, 3), (None, "the join needs several columns, and AutoOntology's link holds one", 4, 4)]
    joins, unmeasured = gaps.joined(pairs, found)
    assert joins == [("bed", "ward", "ward")]
    assert unmeasured == [{"kind": "not measured", "name": "ward without cot (the join needs several columns, and AutoOntology's link holds one)", "missing": 0}]


def test_dates_and_links_of_silver_are_read_in_the_schema_given(tmp_path):
    from bezalel.gold import views
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'main.db'}")
    with engine.begin() as made:
        for schema in ("silver", "staged"):
            made.exec_driver_sql(f"ATTACH DATABASE '{tmp_path / schema}.db' AS {schema}")
            made.exec_driver_sql(f"CREATE TABLE {schema}.ward (ward TEXT, opened DATE, noted DATE)")
        made.exec_driver_sql("INSERT INTO staged.ward VALUES ('a', '2026-02-09', '2026-01-04')")
    config = {"mirror": {"database": "ELSEWHERE", "schemas": {"silver": "S", "mdm": "M"}}, "members": {"unknown": "u", "not_applicable": "n"},
              "objects": [{"name": "ward_fact", "kind": "fact", "source": "silver.ward", "times": {"business": "opened", "recorded": "noted"}}]}
    inventory = [{"tables": [{"name": "ward", "columns": [{"name": "ward", "type": "TEXT"}, {"name": "opened", "type": "DATE"}, {"name": "noted", "type": "DATE"}]}]}]
    dated = [each for each in gaps.measures("staged", config, inventory, []) if each[0] == "ward"][-1]  # the rows, then the dates
    assert gaps.counted(engine, dated)[0]["missing"] == 1
    context = gaps.OnTheStore(views.Context(config, "sqlite", False, False), "staged")
    assert (context.mirror("silver.ward"), context.mirror("mdm.mastering_master")) == ('"staged"."ward"', '"mdm"."mastering_master"')


def test_the_no_master_question_counts_a_value_more_than_one_master_holds():
    assert "more than one" in gaps.no_master_question("ward", "ward_id", "company")


def test_a_join_the_store_refuses_to_probe_is_named_and_the_audit_goes_on(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'none.db'}")
    semantic = gaps.loaded("semantic-views/scripts/semantic_views.py")
    found = gaps.measured(semantic, engine, None, ("bed", "ward", ["ward"]))
    assert gaps.joined([("bed", "ward", ["ward"])], [found])[1] == [{"kind": "not measured", "name": "ward without bed (refused: OperationalError)", "missing": 0}]


def test_a_link_is_counted_in_a_schema_whose_name_needs_quoting(tmp_path):
    from bezalel.gold import views
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'main.db'}")
    with engine.begin() as made:
        made.exec_driver_sql(f"ATTACH DATABASE '{tmp_path / 'staged'}.db' AS \"Staged-2\"")
        made.exec_driver_sql('CREATE TABLE "Staged-2".ward (ward TEXT)')
        made.exec_driver_sql('INSERT INTO "Staged-2".ward VALUES (\'a\')')
    context = gaps.OnTheStore(views.Context({"objects": [], "members": {"unknown": "u", "not_applicable": "n"}}, "sqlite", False, False), "Staged-2")
    with engine.connect() as store:
        assert store.exec_driver_sql(f"SELECT COUNT(*) FROM {context.mirror('silver.ward')}").scalar_one() == 1


def test_a_due_period_no_place_holds_is_a_gap_with_its_ticket():
    missing = [{"folders": "ward/daily-*", "period": "20261207"}, {"folders": "ward/daily-*", "period": "20261208"},
               {"folders": "ward/daily-*", "period": "before 20261130", "ticket": "ward/2"}]
    assert gaps.uncaptured("here", missing) == [
        {"kind": "period not captured", "name": "ward/daily-*, not in here: 20261207, 20261208", "missing": 2},
        {"kind": "period not captured", "name": "ward/daily-*, not in here: before 20261130", "missing": 1, "ticket": "ward/2"}]


def test_an_answer_that_is_no_json_is_no_answer_to_that_question_alone():
    cut = type("Site", (), {"call": lambda self, *each, timeout: 'data: {"sql_code": "SELECT 1", '})()
    assert gaps.asked(cut, {"question": "How many?", "rows": 12, "missing": 3}, OSError)["autoontology"] == "no answer"


def test_a_place_that_cannot_be_listed_is_not_measured_and_is_never_read_as_empty():
    from concurrent.futures import ThreadPoolExecutor

    def refused():
        raise PermissionError("invented address")
    with ThreadPoolExecutor(1) as disk:
        every = {"here": {"ward/daily-*": disk.submit(lambda: ["ward/daily-20261130"])}, "there": {"ward/daily-*": disk.submit(refused)}}
        held, unlisted = gaps.listed(every)
    assert held == {"here": {"ward/daily-*": ["ward/daily-20261130"]}}
    assert unlisted == [{"kind": "not measured", "name": "captures in there (PermissionError)", "missing": 0}]


def test_a_folder_is_not_called_missing_everywhere_while_a_place_is_unlisted():
    inputs, held = {"ward/daily-*": {"nurse"}}, {"here": {"ward/daily-*": []}}
    assert gaps.folder_gaps(inputs, held, every_place=False) == []
    assert [each["kind"] for each in gaps.folder_gaps(inputs, held, every_place=True)] == ["no captured folder"]
