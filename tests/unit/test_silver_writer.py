"""The silver writer without a database (profiling ticket 06): a spec is checked
before any table is made, values are written for the database to cast, and each
link's MDM id is looked up by the master's Dataset Contract, kind and key."""

from __future__ import annotations

import datetime
import json

import pytest

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.silver_writer import rows, spec as specs, writer
from edgar_warehouse.silver_writer.cli import spec_file
from edgar_warehouse.silver_writer.tables import bound_row


def a_spec(**more):
    base = {
        "table": "visit",
        "grain": "one row per visit_id",
        "columns": [
            {"name": "visit_id", "type": "BIGINT", "nullable": False, "definition": None,
             "source": "visit.visit_id", "sensitivity": "none"},
            {"name": "member_id", "type": "VARCHAR", "nullable": True, "definition": None,
             "source": "visit.member_id", "sensitivity": "none"},
            {"name": "amount", "type": "DECIMAL(18,2)", "nullable": True, "definition": "What was paid.",
             "source": "visit.amount", "sensitivity": "none"},
            {"name": "visited_on", "type": "DATE", "nullable": True, "definition": None,
             "source": "visit.visited_on", "sensitivity": "none"},
            {"name": "tags", "type": "VARCHAR[]", "nullable": True, "definition": None,
             "source": "visit.tags", "sensitivity": "none"},
        ],
        "key": ["visit_id"],
        "links": [{"columns": ["member_id"], "kinds": ["person"], "source_code": "fixture.members",
                   "to_part": "member", "source_key": "member_id",
                   "inclusion": 1.0}],
        "time": {"as_of": None, "as_at": "loaded_at", "event_time": "visited_on"},
        "partition": ["visited_on"],
        "load_mode": "append",
        "why": "events are appended and never changed",
    }
    return {**base, **more}


def test_types_land_as_their_silver_type_and_an_unknown_type_is_refused():
    assert specs.silver_type("INTEGER") == specs.silver_type("SMALLINT") == "bigint"  # never narrower
    assert specs.silver_type("HUGEINT") == "numeric(39,0)"
    assert specs.silver_type("DECIMAL(18, 2)") == "numeric(18,2)"
    assert specs.silver_type("STRUCT(a INTEGER)") == specs.silver_type("VARCHAR[]") == specs.silver_type("JSON") == "json"
    assert specs.silver_type("BLOB") == "binary" and specs.silver_type("DOUBLE") == specs.silver_type("FLOAT") == "double"
    assert specs.silver_type("TIMESTAMP WITH TIME ZONE") == "timestamp with time zone"
    with pytest.raises(Blocked, match="No silver type"):
        specs.silver_type("GEOMETRY")


def test_a_spec_is_checked_and_the_writer_adds_loaded_at_and_no_master_id():
    spec = specs.check(a_spec())
    assert specs.columns(spec) == ["visit_id", "member_id", "amount", "visited_on", "tags", "loaded_at"]
    stamped_by_source = a_spec(time={"as_of": None, "as_at": "visited_on", "event_time": None})
    assert "loaded_at" not in specs.columns(specs.check(stamped_by_source))


@pytest.mark.parametrize("change, refused", [
    ({"links": [{"columns": ["member_id"], "kinds": None, "source_code": None, "to_part": "member",
                 "source_key": "member_id", "inclusion": 1.0}]},
     "name the master's kinds and either"),
    ({"table": "t" * 64}, "1 to 63 bytes"),
    ({"key": ["member_id"]}, "never empty"),
    ({"key": ["nope"]}, "The key names"),
    ({"load_mode": "merge"}, "load_mode"),
    ({"time": {"as_of": None, "as_at": "recorded", "event_time": None}}, "as_at names a column"),
    ({"extra": 1}, "A silver table spec holds"),
    ({"may_be_empty": True}, "only on a snapshot"),
    ({"load_mode": "snapshot", "may_be_empty": "yes"}, "may_be_empty is true"),
    ({"grain": None}, "grain is plain words"),
    ({"links": [{"columns": ["member_id"], "kinds": ["person"], "source_code": "x", "source_key": "member_id", "inclusion": 1.5}]}, "inclusion is a share"),
    ({"links": [{"columns": ["member_id", "amount"], "kinds": ["person"], "source_code": "x",
                 "source_key": "member_id"}]}, "one column of the spec"),
    ({"links": [{"columns": ["member_id"], "kinds": "person", "source_code": "x", "source_key": "member_id"}]},
     "name the master's kinds"),
    ({"links": [{"columns": ["member_id"], "kinds": ["person", "person"], "source_code": "x", "source_key": "member_id"}]},
     "name the master's kinds"),
    ({"links": [{"columns": ["member_id"], "kinds": ["security"], "source_code": "x", "source_key": "member_id",
                 "venue": "amount"}]}, "venue names the column"),
    ({"links": [{"columns": ["member_id"], "kinds": ["security"], "identifier": "ticker", "source_key": "member_id",
                 "venue": "no_such_column"}]}, "venue names the column"),
])
def test_a_spec_that_could_not_land_is_refused_before_any_table(change, refused):
    with pytest.raises(Blocked, match=refused):
        specs.check(a_spec(**change))


def value(logical, delivered):
    config = {"table": "invented", "columns": [{"name": "c", "type": logical, "nullable": True}]}
    return bound_row(config, {"c": delivered})["c"]


def test_values_are_prepared_for_typed_database_transport():
    assert value("BIGINT", None) is None
    assert value("BOOLEAN", "true") is True
    assert json.loads(value("JSON", '["a", "b"]')) == ["a", "b"]
    assert value("DATE", "2026-10-08") == datetime.date(2026, 10, 8)
    assert value("VARCHAR", "a\tb\\c\nd") == "a\tb\\c\nd"
    with pytest.raises(Blocked, match="not a nested value"):
        value("VARCHAR", {"a": 1})
    with pytest.raises(Blocked, match="not its column's type"):
        value("DOUBLE", float("nan"))
    aware = datetime.datetime(2026, 10, 8, 12, tzinfo=datetime.timezone.utc)
    assert value("TIMESTAMP WITH TIME ZONE", aware) == aware
    with pytest.raises(Blocked, match="not its column's type"):
        value("TIMESTAMP", aware)


def test_a_refused_value_is_never_shown():
    delivered = "invented invalid date"
    with pytest.raises(Blocked) as refused:
        value("DATE", delivered)
    assert delivered not in str(refused.value)


def test_rows_come_from_json_lines_csv_and_parquet(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    (tmp_path / "a.jsonl").write_text(json.dumps({"visit_id": 1, "tags": ["x"]}) + "\n\n")
    (tmp_path / "a.csv").write_text("visit_id,member_id\n1,\n")
    pq.write_table(pa.table({"visit_id": [1]}), tmp_path / "a.parquet")
    assert list(rows.records(tmp_path / "a.jsonl")) == [{"visit_id": 1, "tags": ["x"]}]
    assert list(rows.records(tmp_path / "a.csv")) == [{"visit_id": "1", "member_id": None}]
    assert list(rows.records(tmp_path / "a.parquet")) == [{"visit_id": 1}]
    with pytest.raises(Blocked, match="Rows are read from"):
        list(rows.records(tmp_path / "a.xml"))


class FakeSink:
    def __init__(self, spec):
        self._spec, self.written = specs.check(spec), None

    def spec(self, table):
        return self._spec

    def write(self, spec, delivered, within=None):
        self.written = list(delivered)
        return {"table": spec["table"], "rows": len(self.written)}


def test_a_row_lands_as_delivered_and_a_master_is_found_by_a_join_never_a_written_id():
    sink = FakeSink(a_spec())
    result = writer.land(sink, "visit", [{"visit_id": 1, "member_id": "m1"}, {"visit_id": 2, "member_id": None}])
    assert sink.written == [{"visit_id": 1, "member_id": "m1"}, {"visit_id": 2, "member_id": None}]
    assert result == {"table": "visit", "rows": 2}


@pytest.mark.parametrize("finds", [{}, {"source_code": "fixture.members", "identifier": "ticker"},
                                   {"identifier": ""}])
def test_a_link_names_either_a_dataset_contract_or_an_identifier(finds):
    link = {"columns": ["member_id"], "kinds": ["person"], "source_key": "member_id", **finds}
    with pytest.raises(Blocked, match="source_code\\) or the identifier"):
        specs.check(a_spec(links=[link]))


def test_a_field_the_spec_does_not_name_is_refused():
    with pytest.raises(Blocked, match="does not name"):
        writer.land(FakeSink(a_spec()), "visit", [{"visit_id": 1, "member_id_mdm_id": "forged"}])


@pytest.mark.parametrize("more", [
    {"links": [], "master_columns": ["member_id"], "master_through": "member"},
    {"links": [], "master_columns": ["nope"]},
    {"links": [], "master_through": ""},
    {"links": []},
    {"links": [], "holds_no_master": False},
    {"links": [], "master_columns": ["member_id"], "holds_no_master": True},
])
def test_a_table_finds_its_master_one_way_and_names_real_columns(more):
    with pytest.raises(Blocked, match="one way|names a column|names the table"):
        specs.check(a_spec(**more))


@pytest.mark.parametrize("more", [{"links": [], "master_columns": ["member_id"]}, {"links": [], "master_through": "member"},
                                  {"links": [], "holds_no_master": True}])
def test_a_table_may_declare_master_columns_or_the_table_it_carries_the_key_of(more):
    assert specs.check(a_spec(**more))["table"] == "visit"


def test_every_silver_spec_of_the_repository_finds_its_master():
    """Operator, 2026-11-22: "every silver table should join to the appropriate master"."""
    from edgar_warehouse.rules import files

    paths = [*files.sources_root().glob("*/silver-*.yaml"), *(files.ROOT / "silver").glob("silver-*.yaml")]
    assert len(paths) >= 20
    for path in paths:
        specs.check(spec_file(path, None))


def test_only_the_set_aside_table_and_the_change_list_hold_no_master():
    """Operator, 2026-11-27: the Set Aside table, which lists records no master holds, is an exception to "every
    silver table should join to the appropriate master"; operator, 2026-12-10: the change list (`changed_partition`),
    a control table of partitions to rebuild, is the other ("Yes, a control table")."""
    from edgar_warehouse.rules import files

    paths = [*files.sources_root().glob("*/silver-*.yaml"), *(files.ROOT / "silver").glob("silver-*.yaml")]
    assert sorted(spec["table"] for spec in map(files.load, paths) if spec.get("holds_no_master")) == [
        "changed_partition", "set_aside"]


CHECKS = [
    {"id": "member_shape", "check": "identifier", "column": "member_id", "type": "cusip", "on_fail": "flag",
     "why": "a member id is a CUSIP"},
    {"id": "one_member_per_day", "check": "one_value", "column": "member_id", "per": "visited_on",
     "on_fail": "flag", "why": "one member visits a day"},
    {"id": "known_member", "check": "in_set", "column": "member_id",
     "values": ["ZZ0000013", "ZZ0000021", "ZZ0000014", "ZZ0000039"], "on_fail": "exception",
     "why": "four members exist"},
]


def test_a_check_flags_its_rows_an_exception_refuses_them_and_an_empty_value_passes():
    sink = FakeSink(a_spec(checks=CHECKS))
    assert specs.columns(sink._spec)[-2:] == ["quality", "loaded_at"]
    valid, other = "ZZ0000013", "ZZ0000021"  # invented, check digits valid
    delivered = [
        {"visit_id": 1, "member_id": valid, "amount": "1", "visited_on": "2026-10-01"},
        {"visit_id": 2, "member_id": valid, "amount": "1", "visited_on": "2026-10-01"},
        {"visit_id": 3, "member_id": other, "amount": "2", "visited_on": "2026-10-01"},  # the day's minority
        {"visit_id": 4, "member_id": "ZZ0000014", "amount": None, "visited_on": None},  # bad check digit
        {"visit_id": 5, "member_id": "ZZ0000047", "amount": "9", "visited_on": "2026-10-02"},  # refused
        {"visit_id": 6, "member_id": valid, "amount": "1", "visited_on": "2026-10-03"},  # a tie: both flagged
        {"visit_id": 7, "member_id": other, "amount": "1", "visited_on": "2026-10-03"},
    ]
    result = writer.land(sink, "visit", delivered)
    assert {r["visit_id"]: r["quality"] for r in sink.written} == {
        1: None, 2: None, 3: ["one_member_per_day"], 4: ["member_shape"],
        6: ["one_member_per_day"], 7: ["one_member_per_day"]}
    assert result["quality"] == {"checks": {"member_shape": {"on_fail": "flag", "rows_failed": 1},
                                            "one_member_per_day": {"on_fail": "flag", "rows_failed": 3},
                                            "known_member": {"on_fail": "exception", "rows_failed": 1}},
                                 "rows_checked": 7, "rows_flagged": 4, "rows_refused": 1}
    with pytest.raises(Blocked, match="does not name"):  # a delivery cannot write its own flags
        writer.land(sink, "visit", [{"visit_id": 1, "quality": None}])


@pytest.mark.parametrize("change, refused", [
    ({"check": "pattern"}, "is one of"),
    ({"check": "in_set", "column": "amount", "values": ["1"], "type": None}, "reads a VARCHAR or a BIGINT column"),
    ({"check": "one_value", "column": "tags", "per": "member_id", "type": None}, "nested values"),
    ({"type": "nope"}, "no identifier type"),
    ({"column": "nope"}, "names a column"),
    ({"on_fail": "withhold"}, "on_fail"),
    ({"why": ""}, "plain words"),
])
def test_a_check_that_could_not_run_is_refused_with_its_spec(change, refused):
    item = {k: v for k, v in {**CHECKS[0], **change}.items() if v is not None}
    with pytest.raises(Blocked, match=refused):
        specs.check(a_spec(checks=[item]))
    with pytest.raises(Blocked, match="takes no exception check"):
        specs.check(a_spec(load_mode="snapshot", checks=[CHECKS[2]]))
    with pytest.raises(Blocked, match="its own id"):
        specs.check(a_spec(checks=[CHECKS[0], CHECKS[0]]))


def test_json_lines_preserves_unquoted_decimal_digits(tmp_path):
    from decimal import Decimal
    path = tmp_path / "exact.jsonl"
    path.write_text('{"amount": 12345678901234567890.12345678, '
                    '"tags": {"fraction": 0.123456789012345678901234567890123, "tiny": 1e-600}}\n')
    delivered = next(rows.records(path))
    assert delivered["amount"] == Decimal("12345678901234567890.12345678")
    assert delivered["tags"] == {"fraction": Decimal("0.123456789012345678901234567890123"),
                                 "tiny": Decimal("1e-600")}


def test_a_load_given_a_results_file_keeps_each_check_s_report(tmp_path, monkeypatch):
    from edgar_warehouse.silver_writer import results

    sink = FakeSink(a_spec(checks=CHECKS))
    delivered = [{"visit_id": 1, "member_id": "ZZ0000013", "amount": "1", "visited_on": "2026-10-01"},
                 {"visit_id": 4, "member_id": "ZZ0000014", "amount": None, "visited_on": None}]
    path = tmp_path / "results.json"
    monkeypatch.delenv(results.ENVIRONMENT, raising=False)
    writer.land(sink, "visit", delivered, results=path)
    kept = results.load(path)
    assert set(kept) == {"visit." + check["id"] for check in CHECKS}
    assert {entry["rows_checked"] for entry in kept.values()} == {2}
    other = tmp_path / "from-environment.json"
    monkeypatch.setenv(results.ENVIRONMENT, str(other))
    writer.land(sink, "visit", delivered)
    assert set(results.load(other)) == set(kept)


def test_bookkeeping_land_can_keep_quality_evidence_out_of_the_mutable_results_file(tmp_path, monkeypatch):
    from edgar_warehouse.silver_writer import writer as silver_writer
    from edgar_warehouse.silver_writer import results

    sink = FakeSink(a_spec(checks=CHECKS))
    delivered = [{"visit_id": 1}]
    monkeypatch.setattr(silver_writer.checks, "run", lambda _spec, rows: (rows, {
        "rows_checked": 1, "rows_flagged": 1, "rows_refused": 0,
        "checks": {"member_shape": {"on_fail": "flag", "rows_failed": 0},
                   "one_member_per_day": {"on_fail": "flag", "rows_failed": 0},
                   "known_member": {"on_fail": "exception", "rows_failed": 0}}}))
    path = tmp_path / "latest-results.json"
    monkeypatch.setenv(results.ENVIRONMENT, str(path))

    writer.land(sink, "visit", delivered, record_quality_results=False)

    assert not path.exists()


def test_in_set_reads_a_bigint_column_with_whole_number_values():
    from edgar_warehouse.silver_writer import checks

    item = {"id": "window_known", "check": "in_set", "column": "visit_id", "values": [1, 3, 5],
            "on_fail": "flag", "why": "A visit number is one of the listed ones."}
    spec = a_spec(checks=[item])
    specs.check(spec)
    _, report = checks.run(spec, [{"visit_id": n} for n in (1, 3, 5, 7, None)])
    assert report["checks"]["window_known"]["rows_failed"] == 1  # the 7; an empty value passes
    for values in (["1"], [True], [1.5], []):  # text, a flag, a fraction or nothing is refused
        with pytest.raises(Blocked, match="whole numbers"):
            specs.check(a_spec(checks=[{**item, "values": values}]))
    with pytest.raises(Blocked, match="as text"):  # a text column still takes text only
        specs.check(a_spec(checks=[{**item, "column": "member_id", "values": [1]}]))


def a_dated_spec(**more):
    """The visit table with a second DATE column and a value with its reason (ticket 175)."""
    spec = a_spec(**more)
    spec["columns"] = [*spec["columns"], *(
        {"name": name, "type": kind, "nullable": True, "definition": None, "source": f"visit.{name}",
         "sensitivity": "none"} for name, kind in (("left_on", "DATE"), ("reason", "VARCHAR")))]
    spec["time"] = {"as_of": None, "as_at": "loaded_at", "event_time": "visited_on"}
    return spec


NOT_AFTER = {"id": "dates_in_order", "check": "not_after", "column": "visited_on", "later": "left_on",
             "on_fail": "flag", "why": "A visit starts before it ends (validity)."}
REASON = {"id": "empty_has_reason", "check": "reason_if_empty", "column": "member_id", "reason": "reason",
          "on_fail": "flag", "why": "A member is missing only with a stated reason (completeness)."}


def test_not_after_flags_a_row_whose_start_is_after_its_end_and_passes_an_empty_date():
    from edgar_warehouse.silver_writer import checks

    spec = a_dated_spec(checks=[NOT_AFTER])
    specs.check(spec)
    rows = [{"visit_id": n, "visited_on": a, "left_on": b} for n, (a, b) in enumerate([
        ("2026-01-01", "2026-01-02"), ("2026-01-02", "2026-01-02"),   # in order, and the same day
        ("2026-01-03", "2026-01-02"),                                   # after: flagged
        (None, "2026-01-02"), ("2026-01-03", None)])]                  # an empty date passes
    _, report = checks.run(spec, rows)
    assert report["checks"]["dates_in_order"]["rows_failed"] == 1


def test_reason_if_empty_flags_an_empty_value_with_no_reason_and_a_value_with_one():
    from edgar_warehouse.silver_writer import checks

    spec = a_dated_spec(checks=[REASON])
    specs.check(spec)
    rows = [{"visit_id": n, "member_id": m, "reason": r} for n, (m, r) in enumerate([
        ("m1", None), (None, "not given"),   # a value alone, or an empty value with its reason: well
        (None, None), ("m1", "not given"),   # an empty value with none, or a value with a reason: flagged
        ("m1", " "), (None, " ")])]           # a blank reason is no reason
    flagged = checks.run(spec, rows)[0]
    assert [r["visit_id"] for r in flagged if r["quality"]] == [2, 3, 5]


@pytest.mark.parametrize("change, refused", [
    ({"later": "member_id"}, "the same type"),                 # a DATE and a text column
    ({"column": "member_id", "later": "reason"}, "date, timestamp or whole-number"),
    ({"later": "nope"}, "names a column"),
    ({"later": "tags"}, "nested values"),
])
def test_not_after_that_could_not_run_is_refused(change, refused):
    with pytest.raises(Blocked, match=refused):
        specs.check(a_dated_spec(checks=[{**NOT_AFTER, **change}]))


@pytest.mark.parametrize("change, refused", [
    ({"reason": "visited_on"}, "VARCHAR"),                     # the reason is text
    ({"reason": "nope"}, "names a column"),
])
def test_reason_if_empty_that_could_not_run_is_refused(change, refused):
    with pytest.raises(Blocked, match=refused):
        specs.check(a_dated_spec(checks=[{**REASON, **change}]))


def test_a_refusal_names_the_sqlstate_and_constraint_never_a_value():
    """A permission error once read as "a value is not its column's type": the reason is now in the message."""
    from types import SimpleNamespace

    from edgar_warehouse.silver_writer.relational import refusal

    error = SimpleNamespace(orig=SimpleNamespace(pgcode="42501", diag=SimpleNamespace(
        constraint_name=None, column_name="invented_column", table_name="invented_table")))
    assert refusal(error) == " (SQLSTATE 42501, column invented_column, table invented_table)"
    assert refusal(ValueError("a secret value 123")) == " (ValueError)"


def test_a_deadlock_or_serialization_failure_tells_the_delivery_to_run_again():
    from edgar_warehouse.silver_writer.relational import delivery_refusal

    class Failed(Exception):
        def __init__(self, pgcode):
            self.orig = type("Orig", (), {"pgcode": pgcode, "diag": None})()

    for pgcode in ("40P01", "40001"):
        assert delivery_refusal("visit", Failed(pgcode)) == "silver.visit: another delivery changed the same rows at once; deliver again"
    assert "SQLSTATE 23505" in delivery_refusal("visit", Failed("23505"))


@pytest.mark.parametrize("pgcode, said", [
    ("53200", "silver.visit: the database server ran short of a resource (53200: memory"),
    ("22P02", "silver.visit: a value is not its column's type (SQLSTATE 22P02)"),
    ("23505", "silver.visit: a storage constraint refused the delivery (SQLSTATE 23505)"),
    ("08006", "silver.visit: the connection to the database was lost"),
    ("42501", "silver.visit: the database refused the delivery (SQLSTATE 42501)"),
    ("40002", "silver.visit: the database refused the delivery (SQLSTATE 40002)"),
])
def test_a_refusal_says_what_its_sqlstate_class_means_and_only_a_value_or_constraint_blames_the_delivery(pgcode, said):
    from edgar_warehouse.silver_writer.relational import delivery_refusal

    class Failed(Exception):
        def __init__(self, pgcode):
            self.orig = type("Orig", (), {"pgcode": pgcode, "diag": None})()

    assert delivery_refusal("visit", Failed(pgcode)).startswith(said)
