"""A test case the rules no longer name is removed from the catalog, and the read-back reports one that is left."""
from bezalel.rules import catalog
from tests.contracts.test_certified_entry import ENTRY, WithCases, planned


class Listing(WithCases):
    """The server also lists its test cases and deletes one by id; like OpenMetadata, it refuses a case that
    holds results unless the delete is recursive."""

    def __call__(self, method, path, body=None, params=None):
        if method == "GET" and path == "/dataQuality/testCases":
            return {"data": list(self.cases.values()), "paging": {}}
        if method == "DELETE" and path.startswith("/dataQuality/testCases/"):
            if (params or {}).get("recursive") != "true":
                raise catalog.CatalogError(f"DELETE {path}: HTTP 400")
            gone = next(name for name, row in self.cases.items() if row["id"] == path.rsplit("/", 1)[-1])
            self.cases.pop(gone)
            return {}
        return super().__call__(method, path, body, params)


def with_cases(tmp_path, entry=None):
    plan = planned(tmp_path, entry)
    full = catalog.plan(tmp_path / "rules")
    return {**plan, "quality_cases": full["quality_cases"], "quality_definitions": full["quality_definitions"]}


def test_a_case_the_rules_no_longer_name_is_removed_on_publish(tmp_path):
    plan = with_cases(tmp_path)
    server = Listing()
    catalog.publish(plan, server)
    assert len(server.cases) == 1

    catalog.publish({**plan, "quality_cases": []}, server)

    assert server.cases == {}


def test_the_read_back_reports_a_case_the_rules_do_not_name(tmp_path):
    plan = with_cases(tmp_path)
    server = Listing()
    catalog.publish(plan, server)
    server.cases["edgartools-rules.silver.units.unit_share.old_limit"] = {
        "id": "old", "name": "old_limit", "fullyQualifiedName": "edgartools-rules.silver.units.unit_share.old_limit"}

    assert any("old_limit" in line for line in catalog.verify(plan, server)["differences"])


def test_a_case_of_another_service_is_left_alone(tmp_path):
    plan = with_cases(tmp_path)
    server = Listing()
    server.cases["another-service.db.schema.table.case"] = {"id": "x", "name": "case",
                                                            "fullyQualifiedName": "another-service.db.schema.table.case"}
    catalog.publish({**plan, "quality_cases": []}, server)

    assert "another-service.db.schema.table.case" in server.cases


def test_a_case_the_rules_still_name_survives_a_second_publish(tmp_path):
    plan = with_cases(tmp_path)
    server = Listing()
    catalog.publish(plan, server)
    catalog.publish(plan, server)

    assert list(server.cases) == [catalog._case_fqn(plan["quality_cases"][0])]
