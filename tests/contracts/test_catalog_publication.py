"""Publish an invented source's catalog and verify its configured output by readback."""

from copy import deepcopy
from urllib.parse import unquote

from bezalel.rules import catalog, files
from tests.support.silver_spec import a_spec


class CatalogServer:
    """OpenMetadata 2.0.2 entity PUT, list and named GET response shapes."""

    PARENT_FIELDS = {"/databases": "service", "/databaseSchemas": "database", "/tables": "databaseSchema"}

    def __init__(self):
        self.entities = {}

    def __call__(self, method, path, body=None, params=None):
        if method == "PUT":
            parent = body[self.PARENT_FIELDS[path]] if path in self.PARENT_FIELDS else None
            fqn = f"{parent}.{body['name']}" if parent else body["name"]
            saved = {**deepcopy(body), "id": fqn, "fullyQualifiedName": fqn}
            self.entities[path, fqn] = saved
            return deepcopy(saved)

        assert method == "GET", (method, path)
        if path == "/system/settings":
            return {"data": []}
        if path == "/dataQuality/testCases":
            return {"data": []}
        if path.startswith("/lineage/"):
            return {"upstreamEdges": [], "downstreamEdges": []}
        if "/name/" in path:
            endpoint, fqn = path.split("/name/", 1)
            return deepcopy(self.entities.get((endpoint, unquote(fqn))))
        assert path in self.PARENT_FIELDS, path
        rows = [deepcopy(row) for (endpoint, _), row in self.entities.items() if endpoint == path]
        if path == "/databaseSchemas":
            rows = [row for row in rows if row["database"] == params["database"]]
        return {"data": rows}


def test_catalog_reads_back_the_configured_table_and_reports_drift(tmp_path):
    rules = tmp_path / "rules"
    (rules / "merge").mkdir(parents=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    source = tmp_path / "sources" / "visits" / "source.yaml"
    source.parent.mkdir(parents=True)
    source.write_text(files.dumps({
        "source": "visits",
        "dataset_contracts": {
            "visit": {"contract": {"record_key": "one visit", "adapter": {"record_key": ["visit_id"]}}},
        },
    }))

    plan = catalog.plan(rules)
    server = CatalogServer()
    catalog.publish(plan, server)
    name = "edgartools-rules.sources.visits.visit"
    stored = server("GET", f"/tables/name/{name}")
    assert stored["columns"] == [{"name": "visit_id", "dataType": "STRING", "description": "Record key."}]
    assert catalog.verify(plan, server)["ok"]

    server.entities["/tables", name]["columns"][0]["dataType"] = "BIGINT"
    assert catalog.verify(plan, server)["differences"] == [f"{name}.columns[0].dataType: differs"]


def test_a_silver_rule_of_each_number_kind_is_a_test_case_of_its_table(tmp_path):
    rules = tmp_path / "rules"
    (rules / "merge").mkdir(parents=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    folder = tmp_path / "sources" / "units"
    folder.mkdir(parents=True)
    (folder / "source.yaml").write_text(files.dumps({"source": "units"}))
    (folder / "profile.yaml").write_text(files.dumps({"source": "units"}))
    spec = a_spec(
        table="unit_share", definition="One share of a unit.", columns=[
            {"name": "unit_id", "type": "BIGINT", "nullable": False, "definition": "The unit.", "source": "u.id",
             "sensitivity": "none"},
            {"name": "cash_pct", "type": "DECIMAL(9,4)", "nullable": True, "definition": "Cash share.",
             "source": "u.cash", "sensitivity": "none"},
            {"name": "other_pct", "type": "DECIMAL(9,4)", "nullable": True, "definition": "Other share.",
             "source": "u.other", "sensitivity": "none"}],
        key=["unit_id"], links=[], holds_no_master=True, partition=["unit_id"],
        time={"as_of": None, "as_at": "loaded_at", "event_time": None},
        dq_checks=[
            {"id": "parts_make_100", "check": "parts_sum", "parts": ["cash_pct", "other_pct"], "total": 100, "tolerance": "0",
             "why": "The shares make the whole unit.", "on_fail": "flag"},
            {"id": "share_not_negative", "check": "at_least", "column": "other_pct", "minimum": 0,
             "why": "A share is never below nothing.", "on_fail": "flag"}])
    (folder / "silver-unit.yaml").write_text(files.dumps(spec))

    cases = {case["name"]: case for case in catalog.plan(rules)["quality_cases"]}

    assert cases["unit_share.parts_make_100"]["entityLink"].endswith(".unit_share>")
    assert cases["unit_share.share_not_negative"]["entityLink"].endswith("::columns::other_pct>")
    assert "The shares make the whole unit." in cases["unit_share.parts_make_100"]["description"]
    assert "A share is never below nothing." in cases["unit_share.share_not_negative"]["description"]


def test_only_a_target_a_load_job_runs_is_a_pipeline_and_its_steps_are_counted_apart(tmp_path):
    rules = tmp_path / "rules"
    (rules / "merge").mkdir(parents=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    (rules / "load-jobs.yaml").write_text(files.dumps({"subpipelines": [{"name": "visits", "source": "visits", "target": "mastering"}]}))
    source = tmp_path / "sources" / "visits" / "source.yaml"
    source.parent.mkdir(parents=True)
    step = {"name": "land", "operation": "silver.land", "key": "visit", "input": {"keys": {"silver": "visit_row"}}}
    source.write_text(files.dumps({
        "source": "visits",
        "dataset_contracts": {"visit": {"contract": {"record_key": "one visit", "adapter": {"record_key": ["visit_id"]}}}},
        "bookkeeping": {"targets": {"mastering": {"grain": "run", "steps": [step]}, "capture": {"grain": "run", "steps": [step]}}},
    }))

    plan = catalog.plan(rules)

    assert [p["name"] for p in plan["pipelines"] if not p["name"].count(":") == 3] == ["source:visits:mastering"]
    assert [p["name"] for p in plan["pipelines"] if p["name"].count(":") == 3] == ["source:visits:mastering:land"]
    counts = catalog.plan_counts(plan)
    assert (counts["pipelines"], counts["lineage_steps"]) == (1, 1)


def test_the_links_the_server_derives_between_services_are_kept_and_not_reported(tmp_path):
    rules = tmp_path / "rules"
    (rules / "merge").mkdir(parents=True)
    (rules / "merge" / "policy.yaml").write_text("version: invented\n")
    (rules / "load-jobs.yaml").write_text(files.dumps({"subpipelines": [{"name": "visits", "source": "visits", "target": "mastering"}]}))
    source = tmp_path / "sources" / "visits" / "source.yaml"
    source.parent.mkdir(parents=True)
    step = {"name": "land", "operation": "silver.land", "key": "visit", "input": {"keys": {"silver": "visit_row"}}}
    source.write_text(files.dumps({
        "source": "visits",
        "dataset_contracts": {"visit": {"contract": {"record_key": "one visit", "adapter": {"record_key": ["visit_id"]}}}},
        "bookkeeping": {"targets": {"mastering": {"grain": "run", "steps": [step]}}},
    }))
    plan = catalog.plan(rules)
    database, pipelines = plan["service"]["name"], plan["pipeline_services"][0]["name"]

    class Derived(CatalogServer):
        """The server also holds the link it derives between the database service and a pipeline service."""
        deleted = []
        PARENT_FIELDS = {**CatalogServer.PARENT_FIELDS, "/pipelines": "service"}

        def __call__(self, method, path, body=None, params=None):
            if method == "DELETE":
                self.deleted.append(path)
                return {}
            if method == "GET" and path.startswith("/lineage/databaseService/"):
                return {"entity": {"id": "db", "name": database, "type": "databaseService"},
                        "nodes": [{"id": "pl", "name": pipelines, "type": "pipelineService"}],
                        "downstreamEdges": [{"fromEntity": "db", "toEntity": "pl"}], "upstreamEdges": []}
            if method == "GET" and path == "/pipelines":
                return {"data": [deepcopy(row) for (endpoint, _), row in self.entities.items()
                                 if endpoint == path and row["service"] == params["service"]]}
            return super().__call__(method, path, body, params)

    server = Derived()
    catalog.publish(plan, server)

    assert server.deleted == []
    assert catalog.verify(plan, server)["ok"]
