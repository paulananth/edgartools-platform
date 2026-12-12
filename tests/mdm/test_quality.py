"""Company mastering ticket 22: data quality before the merge."""

from __future__ import annotations

import copy

import pytest

from edgar_warehouse.mdm import quality
from edgar_warehouse.mdm.adapters import UnsupportedRecord, normalize
from edgar_warehouse.rules import files as _files

SOURCE_CODE = "sec.company.v1"
CONTRACT = _files.mdm_contract("sec.company", SOURCE_CODE)
POLICY = _files.policy()
from edgar_warehouse.mdm.matching import _read
from edgar_warehouse.rules import files

PUBLICATION = {
    "publication_key": "p",
    "revision": 0,
    "artifact_sha256": "a" * 64,
    "member": "m",
}


def sec(name="APPLIED MATERIALS INC /DE", state="DC", street="3050 BOWERS AVENUE"):
    return {
        "cik": 6951,
        "entity_name": name,
        "entity_type": "operating",
        "tickers": ["AMAT"],  # phase 1 (ticket 204) masters listed filers only
        "sic": "3674",
        "state_of_incorporation": state,
        "business_address": {
            "street": street,
            "city": "SANTA CLARA",
            "region": "CA",
            "postal_code": "95054-3299",
            "country": "US",
        },
        "last_sync_run_id": "capture-1",
        "last_synced_at": "2026-01-01T00:00:00+00:00",
        "raw_object_id": "raw-6951",
    }


def read(row, contract=CONTRACT):
    return normalize(
        row, source_code=SOURCE_CODE, contract=contract, publication=PUBLICATION, policy=POLICY
    )


class TestTheSecQualityRule:
    def test_dc_is_blanked_then_the_name_tag_fills_the_state(self):
        found = read(sec())
        assert found["fields"]["state_of_incorporation"] == {"op": "value", "value": "DE"}
        fixes = found["provenance"]["quality"]["fixes"]
        assert fixes["dc_state_is_empty"] == {
            "path": "fields.state_of_incorporation",
            "original": "DC",
        }
        assert fixes["state_from_name_tag"]["original"] is None

    def test_dc_without_a_tag_is_unknown_and_the_original_is_kept(self):
        found = read(sec(name="KESTREL PLC"))
        assert found["fields"]["state_of_incorporation"] == {"op": "unknown"}
        assert found["provenance"]["quality"]["fixes"]["dc_state_is_empty"]["original"] == "DC"

    @pytest.mark.parametrize("name", ["KAIZEN EXAMPLE MOTOR CORP /ADR/", "MCZEPH & CO INC /NEW/"])
    def test_a_tag_that_is_not_a_us_state_fills_nothing(self, name):
        found = read(sec(name=name, state=None))
        assert found["fields"]["state_of_incorporation"] == {"op": "unknown"}
        assert "state_from_name_tag" not in found["provenance"]["quality"].get("fixes", {})

    def test_a_state_sec_already_gives_is_kept(self):
        found = read(sec(state="CA"))
        assert found["fields"]["state_of_incorporation"] == {"op": "value", "value": "CA"}

    def test_the_standard_address_is_a_matching_copy_and_the_shown_address_is_untouched(self):
        found = read(sec())
        assert found["fields"]["address"]["value"]["street"] == "3050 BOWERS AVENUE"
        assert found["fields"]["address"]["value"]["postcode"] == "95054-3299"
        standard = found["provenance"]["matching"]["address"]
        assert standard["street"] == "3050 BOWERS AVE"
        assert standard["postcode"] == "95054"

    def test_a_registered_agent_address_is_withheld_from_matching(self):
        found = read(sec(street="C/O CORPORATION TRUST CENTER 1209 ORANGE STREET"))
        assert "matching.address" in found["provenance"]["quality"]["withheld"]
        assert _read(found, "matching.address") is None
        assert found["fields"]["address"]["value"]["street"].startswith("C/O")

    def test_a_record_with_no_name_is_an_exception_that_never_stops_the_run(self):
        with pytest.raises(UnsupportedRecord) as caught:
            read(sec(name=""))
        assert caught.value.reason == "quality_name_present"
        assert "quality_name_present" in CONTRACT["nonblocking_deferred_reasons"]


def block(**changes):
    body = {
        "version": "test-quality-v1",
        "fixes": [],
        "checks": [
            {"id": "street_known", "test": "placeholder@1", "value": "fields.street",
             "on_fail": "flag", "args": {"values": ["NA"]}},
        ],
    }
    body.update(changes)
    return body


class TestTheBlock:
    @pytest.mark.parametrize(
        ("change", "reason"),
        [
            ({"version": ""}, "names its version"),
            ({"extra": 1}, "version, fixes and checks only"),
            ({"checks": [{"id": "x", "test": "nope@1", "value": "fields.a", "on_fail": "flag"}]}, "unknown test"),
            ({"checks": [{"id": "x", "test": "present@1", "value": "fields.a", "on_fail": "drop"}]}, "exception, withhold or flag"),
            ({"checks": [{"id": "x", "test": "present@1", "value": "row.a", "on_fail": "flag"}]}, "reads fields"),
            ({"checks": [{"id": "x", "test": "in_set@1", "value": "fields.a", "on_fail": "flag"}]}, "needs args"),
            ({"fixes": [{"id": "street_known", "fix": "blank_values@1", "args": {"field": "fields.a", "values": []}}]}, "used twice"),
        ],
    )
    def test_a_block_that_cannot_run_is_refused(self, change, reason):
        with pytest.raises(quality.QualityError, match=reason):
            quality.check_quality(block(**change))

    def test_the_repo_quality_rules_are_valid(self):
        for name in ("sec.company", "gleif", "sec.submissions.person", "sec.ownership"):
            for entry in files.source(name)["dataset_contracts"].values():
                if "quality" in entry["contract"]:
                    quality.check_quality(entry["contract"]["quality"])

    def test_a_flag_only_counts(self):
        result = quality.apply(block(), {"street": "N/A"}, {})
        assert result == {"version": "test-quality-v1", "checks": {
            "street_known": {"kind": "placeholder@1", "failure_action": "flag",
                             "rows_checked": 1, "rows_failed": 1}},
            "flags": ["street_known"]}

    def test_check_outcomes_keep_pass_fail_and_action_separate(self):
        passed = quality.apply(block(), {"street": "1 MAIN ST"}, {})
        assert passed["checks"]["street_known"] == {
            "kind": "placeholder@1", "failure_action": "flag", "rows_checked": 1, "rows_failed": 0}
        withheld = quality.apply(block(checks=[{
            "id": "street_known", "test": "placeholder@1", "value": "fields.street",
            "on_fail": "withhold", "args": {"values": ["NA"]},
        }]), {"street": "N/A"}, {})
        assert withheld["checks"]["street_known"]["failure_action"] == "withhold"
        assert withheld["checks"]["street_known"]["rows_failed"] == 1

    def test_exception_retains_its_failure_and_stops_later_check_evaluation(self):
        rule = block(checks=[
            {"id": "required", "test": "present@1", "value": "fields.name", "on_fail": "exception"},
            {"id": "later", "test": "present@1", "value": "fields.other", "on_fail": "flag"},
        ])
        with pytest.raises(UnsupportedRecord) as caught:
            quality.apply(rule, {"name": None}, {})
        assert caught.value.detail["quality"]["checks"] == {
            "required": {"kind": "present@1", "failure_action": "exception",
                         "rows_checked": 1, "rows_failed": 1}}

    def test_a_reference_table_is_pinned_by_its_hash(self):
        item = {"id": "state_code_known", "test": "in_reference@1", "value": "fields.state",
                "on_fail": "flag", "args": {"table": "sec-place-codes", "sha256": "0" * 64}}
        with pytest.raises(quality.QualityError, match="pinned sha256"):
            quality.apply(block(checks=[item]), {"state": "DE"}, {})

    @pytest.mark.parametrize(
        ("lei", "ok"),
        [("HWUPKR0MPOU8FGXBT394", True), ("HWUPKR0MPOU8FGXBT395", False), ("SHORT", True)],
    )
    def test_a_declared_identifiers_check_digit(self, lei, ok):
        # A value of the wrong shape passes: only the check digit is this check's (`present@1` asks for a value).
        assert quality.CHECKS["identifier_check_digit@1"][0](lei, {"identifier": "lei"}) is ok

    def test_a_value_of_the_wrong_shape_is_refused_by_its_format(self):
        from edgar_warehouse.mdm.identifier_types import TYPES

        assert TYPES["lei"].refusal("SHORT")[1] == "invalid_lei"

    def test_counts_per_fix_and_check(self):
        found = [read(sec()), read(sec(name="SHELL PLC", street="1209 ORANGE STREET"))]
        rejected = [{"reason": "quality_name_present"}, {"reason": "unsupported_identity_kind"}]
        assert quality.counts(found, rejected) == {
            "fixed:dc_state_is_empty": 2,
            "fixed:standard_address": 2,
            "fixed:state_from_name_tag": 1,
            "exception:name_present": 1,
            "withheld:matching.address": 1,
        }


def source_folder(tmp_path):
    """A folder to write a source into, with the provider registry beside it as `sources/` holds it."""
    import shutil

    (tmp_path / files.PROVIDERS).write_text(files.dumps(files.combined(files.sources_root() / files.PROVIDERS)))
    return tmp_path / "source"


class TestTheFiles:
    def test_quality_rides_in_the_contract_and_writes_back_to_its_own_file(self, tmp_path):
        body = files.source("sec.company")
        assert body["dataset_contracts"]["sec.company.v1"]["contract"]["quality"]["version"] == (
            "sec-company-quality-v1"
        )
        folder = source_folder(tmp_path)
        files.write_source(body, folder)
        assert (folder / "quality.yaml").exists()
        assert "quality" not in files.load(folder / "source.yaml")["dataset_contracts"]["sec.company.v1"]["contract"]
        assert files.load_source(folder / "source.yaml") == body

    def test_quality_written_inside_the_contract_is_refused(self, tmp_path):
        body = copy.deepcopy(files.source("sec.company"))
        folder = source_folder(tmp_path)
        files.write_source(body, folder)
        text = files.load(folder / "source.yaml")
        text["dataset_contracts"]["sec.company.v1"]["contract"]["quality"] = {"version": "x"}
        (folder / "source.yaml").write_text(files.dumps(text), encoding="utf-8")
        with pytest.raises(files.RulesFileError, match="not in the contract"):
            files.load_source(folder / "source.yaml")

    def test_quality_for_a_contract_the_source_lacks_is_refused(self, tmp_path):
        folder = source_folder(tmp_path)
        files.write_source(files.source("gleif"), folder)
        (folder / "quality.yaml").write_text(
            files.dumps({"version": "v", "quality": {"gleif.none.v1": {"checks": []}}}), encoding="utf-8"
        )
        with pytest.raises(files.RulesFileError, match="not a Dataset Contract"):
            files.load_source(folder / "source.yaml")


class TestTheReviewFixes:
    def test_a_withheld_street_withholds_the_whole_address_but_not_its_postcode(self):
        record = {"provenance": {"quality": {"withheld": ["matching.address.street"]}}}
        assert quality.withheld(record, "matching.address")
        assert quality.withheld(record, "matching.address.street")
        assert not quality.withheld(record, "matching.address.postcode")

    def test_the_matching_copy_leaves_out_the_suite(self):
        block_ = block(fixes=[{"id": "standard_address", "fix": "standardize_address@1",
                               "args": {"field": "fields.address", "into": "matching.address"}}], checks=[])
        matching: dict = {}
        found = quality.apply(block_, {"address": {"street": "100 Main Street Suite 200", "street2": "Floor 3"}},
                              matching)
        assert matching["address"] == {"street": "100 MAIN ST"}
        assert found["fixes"]["standard_address"]["original"]["street"] == "100 Main Street Suite 200"

    def test_an_address_already_standard_is_copied_but_not_counted_as_fixed(self):
        block_ = block(fixes=[{"id": "standard_address", "fix": "standardize_address@1",
                               "args": {"field": "fields.address", "into": "matching.address"}}], checks=[])
        matching: dict = {}
        found = quality.apply(block_, {"address": {"street": "1 MAIN ST", "postcode": "10001"}}, matching)
        assert matching["address"] == {"street": "1 MAIN ST", "postcode": "10001"}
        assert "fixes" not in found

    def test_a_contract_without_matching_still_gets_the_matching_copy(self):
        contract = copy.deepcopy(CONTRACT)
        contract["adapter"].pop("matching", None)
        found = read(sec(), contract=contract)
        assert found["provenance"]["matching"]["address"]["street"] == "3050 BOWERS AVE"

    def test_a_refused_export_writes_nothing(self, tmp_path):
        body = copy.deepcopy(files.source("sec.company"))
        body["dataset_contracts"]["sec.company.v1"]["contract"]["quality"].pop("version")
        with pytest.raises(files.RulesFileError, match="named quality version"):
            files.write_source(body, tmp_path)
        assert not list(tmp_path.iterdir())

    @pytest.mark.parametrize("kind", ["source", "merge"])
    def test_each_kind_reads_and_writes_its_whole_layout(self, kind, tmp_path):
        read_, write = files.LAYOUT[kind]
        main = {"source": files.sources_root() / "gleif" / "source.yaml",
                "merge": files.ROOT / "merge" / "policy.yaml"}[kind]
        body = read_(main)
        out = tmp_path / (main.relative_to(files.ROOT) if main.is_relative_to(files.ROOT) else main.relative_to(files.ROOT.parent))
        if kind == "source":
            source_folder(out.parent.parent.mkdir(parents=True) or out.parent.parent)
        write(body, out)
        assert read_(out) == body


class TestExceptions:
    def test_registration_refuses_an_exception_that_could_stop_the_run(self):
        from edgar_warehouse.mdm.store import register_dataset

        contract = copy.deepcopy(CONTRACT)
        contract["nonblocking_deferred_reasons"] = []
        with pytest.raises(ValueError, match="quality_name_present"):
            register_dataset(None, SOURCE_CODE, contract)

    def test_every_repo_exception_is_non_blocking(self):
        for name in ("sec.company", "gleif", "sec.submissions.person", "sec.ownership",
                     "iapd.adv", "sec.nport.security", "sec.thirteenf.securities"):
            for entry in files.source(name)["dataset_contracts"].values():
                if "quality" in entry["contract"]:
                    assert quality.exception_reasons(entry["contract"]["quality"]) <= set(
                        entry["contract"].get("nonblocking_deferred_reasons", [])
                    )

    def test_a_street_in_another_script_is_kept_not_read_as_a_placeholder(self):
        assert quality._standard_line("ΣΑΡΑΚΗΝΟΙ 0") == "ΣΑΡΑΚΗΝΟΙ 0"
        assert quality._placeholder("ΣΑΡΑΚΗΝΟΙ 0", {"values": ["NA"]})


@pytest.mark.parametrize(
    ("line", "standard"),
    [
        ("1 Flatbush Avenue", "1 FLATBUSH AVE"),
        ("200 Aptos Street Suite 5", "200 APTOS ST"),
        ("2 Gansevoort Street, 9th Floor", "2 GANSEVOORT ST"),
        ("10 Main St # 12", "10 MAIN ST"),
        ("Unit 4, 7 Roomy Road", "7 ROOMY RD"),
    ],
)
def test_a_suite_is_left_out_but_a_street_that_starts_like_one_is_kept(line, standard):
    assert quality._standard_line(line) == standard


def test_a_parent_code_must_agree_with_the_reference_hierarchy(monkeypatch):
    from edgar_warehouse.rules import files

    rows = [{"code": "TOP", "parent_code": None}, {"code": "MID", "parent_code": "TOP"},
            {"code": "LEAF", "parent_code": "MID"}]
    monkeypatch.setattr(files, "reference_pin", lambda name, root=None: {"sha256": "a" * 64})
    monkeypatch.setattr(files, "pinned_reference", lambda name, root=None: rows)
    quality._reference_parents.cache_clear()
    item = {"id": "group_under_its_parent", "test": "in_hierarchy@1", "value": "fields.group",
            "on_fail": "flag", "args": {"table": "test-groups", "sha256": "a" * 64, "field": "fields.parent_group"}}
    block = {"version": "test-quality-v1", "checks": [item]}
    quality.check_quality(block)
    assert quality.apply(block, {"group": "leaf", "parent_group": " mid "}, {}) == {
        "version": "test-quality-v1", "checks": {"group_under_its_parent": {
            "kind": "in_hierarchy@1", "failure_action": "flag", "rows_checked": 1, "rows_failed": 0}}}
    assert quality.apply(block, {"group": "LEAF", "parent_group": "TOP"}, {})["flags"] == ["group_under_its_parent"]
    assert quality.apply(block, {"group": "TOP", "parent_group": "MID"}, {})["flags"] == ["group_under_its_parent"]
    for fields in ({"group": "LEAF"}, {"group": "UNKNOWN", "parent_group": "TOP"}, {"parent_group": "TOP"},
                   {"group": "TOP", "parent_group": " "}):
        assert "flags" not in quality.apply(block, fields, {})
    quality._reference_parents.cache_clear()
    with pytest.raises(quality.QualityError, match="pinned sha256"):
        quality.apply({**block, "checks": [{**item, "args": {**item["args"], "sha256": "0" * 64}}]},
                      {"group": "LEAF", "parent_group": "MID"}, {})
    quality._reference_parents.cache_clear()


# The Person checks (rebuild ticket 10; operator, 2026-10-02, "Proposed set"),
# in both feeds that master a Person. Every name here is invented.
PERSON_CONTRACTS = [
    ("sec.submissions.person", "sec.submissions.person.v1"),
    ("sec.ownership", "sec.ownership.reporting_owner.v1"),
]


@pytest.mark.parametrize("source, code", PERSON_CONTRACTS)
class TestPersonName:
    @pytest.mark.parametrize("name", ["Zoë Brontë-Ångström", "Kieran M. O\u2019Sullivan", "Linda Marbán, Ph.D.",
                                      "OTIS CLARENCE JR", "Søren Ødegård III", "李 小龙"])
    def test_a_name_is_kept_as_filed(self, source, code, name):
        block = files.mdm_contract(source, code)["quality"]
        fields = {"legal_name": name}
        quality.apply(block, fields, None)
        assert fields == {"legal_name": name}

    @pytest.mark.parametrize("name", ["123", "*", "(1) 2", "--"])
    def test_a_name_with_no_letter_is_an_exception_that_never_stops_the_run(self, source, code, name):
        contract = files.mdm_contract(source, code)
        with pytest.raises(UnsupportedRecord) as caught:
            quality.apply(contract["quality"], {"legal_name": name}, None)
        assert caught.value.reason == "quality_legal_name_has_letter"
        assert caught.value.reason in contract["nonblocking_deferred_reasons"]

    def test_a_bad_cik_never_stops_the_run(self, source, code):
        reasons = files.mdm_contract(source, code)["nonblocking_deferred_reasons"]
        assert {"invalid_cik", "missing_record_identity"} <= set(reasons)


def test_every_reason_an_ownership_link_sets_aside_never_stops_the_run():
    contract = files.mdm_contract("sec.ownership", "sec.ownership.reporting_owner.v1")
    links = contract["adapter"]["relationships"]
    reasons = {link[rule]["reason"] for link in links for rule in ("ends", "interval")}
    assert reasons == {"relationship_end_missing", "invalid_relationship_interval"}
    # A date that is not one (invalid_time) waits too.
    assert reasons | {"invalid_time"} <= set(contract["nonblocking_deferred_reasons"])


# The run report checks (rebuild ticket 10; operator, 2026-10-02, "Proposed set"):
# reported on every run, never blocking. Every value here is invented.
def assertion_of(source="feed.a", effective_at=None, **fields):
    return {"source_code": source, "effective_at": effective_at,
            "fields": {k: ({"op": "unknown"} if v is None else {"op": "value", "value": v}) for k, v in fields.items()}}


class TestRunChecks:
    def test_records_set_aside_and_empty_rate_per_field(self):
        batch = quality.profile(
            [assertion_of(name="A", city=None), assertion_of(name="B", city="X"), assertion_of(name="", city=None)],
            [{"source_code": "feed.a", "reason": "quality_name_present"}])
        (checks,) = quality.run_checks([batch], as_of="2026-10-14T00:00:00+00:00").values()
        assert checks["records"] == 4 and checks["set_aside"] == 1
        assert checks["empty_rate"] == {"city": 0.6667, "name": 0.3333}

    def test_batches_add_up_per_source(self):
        one = quality.profile([assertion_of(name="A")], [])
        two = quality.profile([assertion_of(name=None), assertion_of("feed.b", name="C")], [])
        checks = quality.run_checks([one, two], as_of="2026-10-14T00:00:00+00:00")
        assert checks["feed.a"]["records"] == 2 and checks["feed.a"]["empty_rate"] == {"name": 0.5}
        assert checks["feed.b"]["records"] == 1

    def test_the_newest_record_and_its_age_in_days(self):
        batch = quality.profile([assertion_of(effective_at="2026-10-01T00:00:00+00:00", name="A"),
                                 assertion_of(effective_at="2026-10-11T12:00:00+00:00", name="B")], [])
        (checks,) = quality.run_checks([batch], as_of="2026-10-14T00:00:00+00:00").values()
        assert checks["newest"] == "2026-10-11T12:00:00+00:00" and checks["newest_age_days"] == 2.5

    def test_a_feed_that_states_no_time_reports_its_age_as_unknown(self):
        batch = quality.profile([assertion_of(name="A")], [])
        (checks,) = quality.run_checks([batch], as_of="2026-10-14T00:00:00+00:00").values()
        assert checks["newest"] is None and checks["newest_age_days"] is None

    def test_a_field_a_record_leaves_out_is_empty(self):
        batch = quality.profile([assertion_of(name="A", city="X"), assertion_of(name="B")], [])
        (checks,) = quality.run_checks([batch], as_of="2026-10-14T00:00:00+00:00").values()
        assert checks["empty_rate"] == {"city": 0.5, "name": 0.0}

    def test_every_record_set_aside_has_no_empty_rate(self):
        batch = quality.profile([], [{"source_code": "feed.a"}, {"source_code": "feed.a"}])
        assert quality.run_checks([batch], as_of="2026-10-14T00:00:00+00:00") == {"feed.a": {
            "records": 2, "set_aside": 2, "empty_rate": {}, "newest": None, "newest_age_days": None}}

    def test_nothing_committed_reports_nothing(self):
        assert quality.run_checks([], as_of="2026-10-14T00:00:00+00:00") == {}
