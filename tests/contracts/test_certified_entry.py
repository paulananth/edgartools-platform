"""A Certified entry in a source's rules is refused unless the dataset holds all five parts; invented data only."""
from copy import deepcopy

import pytest

from bezalel.rules import certified, files
from tests.contracts.test_catalog_publication import CatalogServer
from tests.support.silver_spec import a_spec

ENTRY = {"date": "2026-12-14", "tables": ["visit_row"]}


def spec(**more):
    columns = [{"name": "visit_id", "type": "BIGINT", "nullable": False, "definition": "The visit.", "source": "v.id",
                "sensitivity": "none"},
               {"name": "share", "type": "DECIMAL(9,4)", "nullable": True, "definition": "A share.", "source": "v.share",
                "sensitivity": "none"}]
    return a_spec(table="visit_row", definition="One visit.", columns=columns, key=["visit_id"], links=[],
                  holds_no_master=True, partition=["visit_id"], time={"as_of": None, "as_at": "loaded_at", "event_time": None},
                  dq_checks=[{"id": "share_not_negative", "check": "at_least", "column": "share", "minimum": 0,
                              "why": "A share is never below nothing.", "on_fail": "flag"}], **more)


def project(root, *, entry=ENTRY, owner="data-engineering-team", silver=None, landed=True, layers=("silver",)):
    tmp_path = root / f"project{len(list(root.iterdir()))}"
    folder = tmp_path / "sources" / "visits"
    folder.mkdir(parents=True)
    (folder / "silver-visit.yaml").write_text(files.dumps(silver or spec()))
    destination = tmp_path / "destination"
    destination.mkdir()
    (destination / "authorised_data_sharing.yaml").write_text(files.dumps({"layers": {name: {} for name in layers}}))
    rules = tmp_path / "rules"
    rules.mkdir()
    body = {"source": "visits"}
    if owner:
        body["owner"] = owner
    if entry is not None:
        body["certified"] = entry
    if landed:
        body["bookkeeping"] = {"targets": {"silver": {"silver": [{"name": "land", "land": {"silver": "visit_row", "table": "v"}}]}}}
    return body, folder, rules


def refused(tmp_path, **options):
    body, folder, rules = project(tmp_path, **options)
    return certified.refusals(body, folder, rules)


def test_a_dataset_that_holds_all_five_parts_is_accepted(tmp_path):
    assert refused(tmp_path) == []


BUILT, READ = {"reads": "raw_visit", "silver": "visit_row"}, {"reads": "visit_row", "silver": "visit_total"}


@pytest.mark.parametrize("target, reasons", [
    ({"silver": [{"name": "rows", "derive": BUILT}]}, 0),  # as a source file writes it
    ({"steps": [{"name": "rows", "operation": "silver.derive", "input": {"keys": BUILT}}]}, 0),  # as the loader reads it
    ({"silver": [{"name": "rows", "derive": READ}]}, 1),
    ({"steps": [{"name": "rows", "operation": "silver.derive", "input": {"keys": READ}}]}, 1),
])
def test_a_table_a_target_derives_has_its_lineage_and_one_it_only_reads_has_none(tmp_path, target, reasons):
    body, folder, rules = project(tmp_path, landed=False)
    body["bookkeeping"] = {"targets": {"silver": target}}
    found = certified.refusals(body, folder, rules)
    assert len(found) == reasons and all("no lineage" in reason for reason in found)


def test_a_source_with_no_certified_entry_is_not_asked_anything(tmp_path):
    assert refused(tmp_path, entry=None, owner=None) == []


@pytest.mark.parametrize("entry, message", [
    ({**ENTRY, "date": "yesterday"}, "date"),
    ({**ENTRY, "tables": []}, "tables"),
    ({key: value for key, value in ENTRY.items() if key != "date"}, "holds"),
    ({**ENTRY, "approver": "data-engineering-team"}, "holds"),      # no person or team signs a certification
    ({**ENTRY, "words": ["Certify the visit tables"]}, "holds"),
    ({**ENTRY, "extra": 1}, "holds"),
])
def test_an_entry_without_its_date_or_tables_or_with_an_approval_is_refused(tmp_path, entry, message):
    assert any(message in reason for reason in refused(tmp_path, entry=entry))


def test_a_dataset_with_no_owner_is_refused(tmp_path):
    assert any("owner" in reason for reason in refused(tmp_path, owner=None))


def test_a_table_with_no_description_is_refused(tmp_path):
    silver = spec()
    silver["definition"] = None
    assert any("description" in reason for reason in refused(tmp_path, silver=silver))
    silver = spec()
    silver["columns"][1]["definition"] = ""
    assert any("share" in reason and "description" in reason for reason in refused(tmp_path, silver=silver))


def test_a_field_with_no_sensitivity_label_is_refused(tmp_path):
    silver = spec()
    del silver["columns"][1]["sensitivity"]
    assert any("sensitivity" in reason for reason in refused(tmp_path, silver=silver))


def test_a_table_no_target_of_the_source_lands_is_refused_for_lack_of_lineage(tmp_path):
    assert any("lineage" in reason for reason in refused(tmp_path, landed=False))


def test_a_table_with_no_quality_rule_is_refused(tmp_path):
    silver = spec()
    silver["dq_checks"] = []
    assert any("quality" in reason for reason in refused(tmp_path, silver=silver))


def test_a_table_outside_the_exposure_ceiling_is_refused(tmp_path):
    assert any("exposure" in reason for reason in refused(tmp_path, layers=("mdm",)))
    assert any("visit_missing" in reason for reason in refused(tmp_path, entry={**ENTRY, "tables": ["visit_missing"]}))


def test_rules_check_refuses_a_source_whose_certified_entry_is_refused(tmp_path):
    body, folder, rules = project(tmp_path, owner=None, landed=False)
    (folder / "source.yaml").write_text(files.dumps(body))
    answer = files.check(["visits"], root=rules)
    assert answer["source:visits"].startswith("refused")


class Tagged(CatalogServer):
    """The server for the Certified tag: a table keeps tags and its certification, a PATCH adds or removes them, and a GET
    returns them."""

    def __call__(self, method, path, body=None, params=None):
        if path == "/system/settings":
            return {"data": [{"config_type": "assetCertificationSettings", "config_value": {"validityPeriod": "P90D"}}]}
        if method == "PATCH" and path.startswith("/tables/"):
            key = next(key for key, row in self.entities.items() if key[0] == "/tables" and row["id"] == path.split("/")[-1])
            row = self.entities[key]
            for operation in body:
                tags = row.setdefault("tags", [])
                if operation["op"] == "add" and operation["path"] == "/tags/-":
                    tags.append(operation["value"])
                elif operation["op"] == "add" and operation["path"] == "/certification":
                    row["certification"] = operation["value"]
                elif operation["op"] == "remove" and operation["path"].startswith("/tags/"):
                    tags.pop(int(operation["path"].split("/")[-1]))
            return row
        return super().__call__(method, path, body, params)


def planned(tmp_path, entry):
    from bezalel.rules import catalog

    rules = tmp_path / "rules"
    (rules / "merge").mkdir(parents=True, exist_ok=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    folder = tmp_path / "sources" / "units"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "source.yaml").write_text(files.dumps({"source": "units", "owner": "data-engineering-team",
                                                     **({"certified": entry} if entry else {})}))
    (folder / "profile.yaml").write_text(files.dumps({"source": "units"}))
    (folder / "silver-unit.yaml").write_text(files.dumps({**spec(), "table": "unit_share"}))
    return {**catalog.plan(rules), "quality_cases": [], "quality_definitions": []}  # the fake server holds no test cases


def test_certified_tables_carry_the_certified_tag_and_it_is_read_back(tmp_path):
    from bezalel.rules import catalog

    plan = planned(tmp_path, {**ENTRY, "tables": ["unit_share"]})
    server = Tagged()
    catalog.publish(plan, server)

    table = server.entities["/tables", "edgartools-rules.silver.units.unit_share"]
    assert [tag["tagFQN"] for tag in table["tags"]].count("governance.Certified") == 1
    assert catalog.verify(plan, server)["ok"]
    assert {c["name"] for c in plan["classifications"]} >= {"governance"}

    table["tags"] = [tag for tag in table["tags"] if tag["tagFQN"] != "governance.Certified"]
    assert any("Certified" in line for line in catalog.verify(plan, server)["differences"])


def test_a_table_that_is_no_longer_certified_loses_the_tag_and_the_gold_and_silver_marks_stay(tmp_path):
    from bezalel.rules import catalog

    server = Tagged()
    catalog.publish(planned(tmp_path, {**ENTRY, "tables": ["unit_share"]}), server)
    uncertified = planned(tmp_path, None)

    catalog.publish(uncertified, server)

    assert "governance.Certified" not in [tag["tagFQN"] for tag in
                                          server.entities["/tables", "edgartools-rules.silver.units.unit_share"]["tags"]]
    assert catalog.verify(uncertified, server)["ok"]
    assert uncertified["certifications"] == planned(tmp_path, {**ENTRY, "tables": ["unit_share"]})["certifications"]


class WithCases(Tagged):
    """The server also keeps test cases and the latest result posted to each."""

    RESULTS = "/dataQuality/testCases/testCaseResults/"

    def __init__(self):
        super().__init__()
        self.cases = {}

    def __call__(self, method, path, body=None, params=None):
        from urllib.parse import unquote

        from bezalel.rules import catalog

        if method == "PUT" and path == "/dataQuality/testCases":
            name = catalog._case_fqn(body)
            self.cases[name] = {**body, "fullyQualifiedName": name, "id": name}
            return self.cases[name]
        if method == "GET" and path.startswith("/dataQuality/testCases/name/"):
            return self.cases.get(unquote(path.split("/name/", 1)[1]))
        if method == "POST" and path.startswith(self.RESULTS):
            self.cases[unquote(path[len(self.RESULTS):])]["testCaseResult"] = body
            return body
        if path.startswith(self.RESULTS):
            return {"data": []}
        return super().__call__(method, path, body, params)


def test_a_certified_datasets_rule_with_no_result_fails_the_read_back_and_a_result_clears_it(tmp_path):
    from bezalel.rules import catalog

    plan = {**planned(tmp_path, {**ENTRY, "tables": ["unit_share"]})}
    plan["quality_cases"] = catalog.plan(tmp_path / "rules")["quality_cases"]
    plan["quality_definitions"] = catalog.plan(tmp_path / "rules")["quality_definitions"]
    server = WithCases()
    catalog.publish(plan, server)

    without = catalog.verify(plan, server)
    assert not without["ok"]
    assert any("unit_share.share_not_negative" in line and "no result" in line for line in without["differences"])

    case, = plan["quality_cases"]
    server("POST", WithCases.RESULTS + catalog._case_fqn(case).replace('"', "%22"), {"timestamp": 1, "testCaseStatus": "Success"})
    assert catalog.verify(plan, server)["ok"]


def test_an_uncertified_datasets_rule_with_no_result_is_not_a_difference(tmp_path):
    from bezalel.rules import catalog

    plan = planned(tmp_path, None)
    plan["quality_cases"] = catalog.plan(tmp_path / "rules")["quality_cases"]
    plan["quality_definitions"] = catalog.plan(tmp_path / "rules")["quality_definitions"]
    server = WithCases()
    catalog.publish(plan, server)

    assert catalog.verify(plan, server)["ok"]


REVIEW = {"profiled": "2026-12-16", "rows": 12944, "findings": 0}


def reviewed(**more):
    silver = spec()
    del silver["dq_checks"]
    silver["dq_review"] = {**REVIEW, **more}
    return silver


def test_a_table_with_no_check_but_a_review_of_its_profile_is_accepted(tmp_path):
    assert refused(tmp_path, silver=reviewed()) == []


@pytest.mark.parametrize("more", [
    {"findings": 3},                    # a measured defect needs a check
    {"words": ["Profiled, no defect found"]},  # a review needs no person's words: only what the profile measured
    {"profiled": "16 December"},        # a day, as YYYY-MM-DD
    {"rows": -1},                       # a whole number of rows
    {"rows": True},
    {"extra": 1},                       # only the four keys
])
def test_a_review_that_is_not_whole_is_refused_and_the_table_has_no_quality_rule(tmp_path, more):
    assert any("review" in reason or "quality" in reason for reason in refused(tmp_path, silver=reviewed(**more)))


def test_a_review_never_expires(tmp_path):
    assert refused(tmp_path, silver=reviewed(profiled="2020-01-01")) == []


def test_a_source_read_as_the_loader_reads_it_lands_its_table_by_a_silver_land_step(tmp_path):
    body, folder, rules = project(tmp_path, landed=False)
    body["bookkeeping"] = {"targets": {"silver": {"steps": [
        {"name": "read", "operation": "source.read", "input": {"contract": "c"}},
        {"name": "land_visit_row", "operation": "silver.land", "input": {"keys": {"silver": "visit_row"}}}]}}}

    assert certified.refusals(body, folder, rules) == []
    assert any("lineage" in reason for reason in refused(tmp_path, landed=False))  # a source that lands nothing is still refused


def test_rules_check_accepts_a_real_source_whose_table_a_target_lands():
    from pathlib import Path
    body = files.load_source(files.sources_root(files.ROOT) / "sec.ipo" / "source.yaml")
    body = {**body, "certified": {"date": "2026-12-16", "tables": ["ipo_filing"]}}

    assert certified.refusals(body, files.sources_root(files.ROOT) / "sec.ipo", files.ROOT) == []
