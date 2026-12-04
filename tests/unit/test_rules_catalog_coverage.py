"""Catalog coverage follows configuration rather than a fixed entity list."""
import json
import shutil

import pytest

from edgar_warehouse.rules import catalog, files, mapdoc
from tests.support.patching import checked


@pytest.mark.usefixtures("use_mini_rules")
def test_every_source_and_standalone_target_has_a_native_pipeline():
    plan = catalog.plan()
    expected = {}
    for folder, scope, filename in ((files.sources_root(), "source", "source.yaml"), (files.ROOT / "pipelines", "pipeline", "pipeline.yaml")):
        for path in sorted(folder.glob("*/" + filename)):
            body = files.load_source(path) if scope == "source" else files.load(path)
            for target, definition in (body.get("bookkeeping", {}).get("targets") or {}).items():
                expected[f"{scope}:{path.parent.name}:{target}"] = definition
    actual = {p["name"]: p for p in plan["pipelines"] if not catalog._is_step(p)}
    assert set(actual) == set(expected)
    assert {p["name"] for p in plan["pipelines"] if catalog._is_step(p)} == {
        f"{name}:{step['name']}" for name, definition in expected.items() if name.startswith("source:")
        for step in catalog._steward_steps(definition)}
    for name, definition in expected.items():
        tasks = {t["name"]: t for t in actual[name]["tasks"]}
        assert set(tasks) == {s["name"] for s in definition["steps"]}
        for step in definition["steps"]:
            assert tasks[step["name"]]["taskType"] == step["operation"]
            assert set(tasks[step["name"]]["downstreamTasks"]) == {
                s["name"] for s in definition["steps"] if step["name"] in s.get("requires", [])}
            assert all(check in tasks[step["name"]]["description"] for check in step.get("checks", []))
        assert "state" not in actual[name]  # definitions are not activation evidence


@pytest.mark.usefixtures("use_mini_rules")
def test_new_pipeline_is_discovered_without_mdm_or_entity_code(tmp_path):
    root = tmp_path / "rules"
    shutil.copytree(files.ROOT, root)
    shutil.copytree(files.sources_root(), root.parent / "sources")
    path = root / "pipelines" / "invented-flow" / "pipeline.yaml"
    path.parent.mkdir()
    path.write_text(files.dumps({"pipeline": "invented-flow", "bookkeeping": {"version": 1, "targets": {
        "archive": {"steps": [{"name": "copy", "operation": "artifact.copy", "requires": [], "checks": ["output.receipt"]}], "checks": ["work.accounting"]}}}}))
    plan = catalog.plan(root)
    assert next(p for p in plan["pipelines"] if p["name"] == "pipeline:invented-flow:archive")["tasks"][0]["taskType"] == "artifact.copy"
    document = mapdoc.documents(root)[path.with_name("MAPPING.xlsx")]
    assert "Pipeline steps" in document[1]
    assert any("artifact.copy" in row for row in document[1]["Pipeline steps"])


@pytest.mark.usefixtures("use_mini_rules")
def test_pinned_relationship_types_and_endpoints_are_explicit_in_catalog_and_workbook():
    root = files.ROOT
    policy = files.policy(root)
    rows = files.pinned_reference(policy["relationships"]["pin"], root)
    definitions = [r for r in rows if r["parent_code"] is None]
    plan = catalog.plan(root)
    actual = {t["name"]: t for t in plan["tables"] if t["databaseSchema"] == catalog.fqn(catalog.SERVICE, "mdm", "relationships")}
    assert set(actual) == {r["code"] for r in definitions}
    terms = {term["name"]: term for term in plan["glossary_terms"]}
    assert plan["domain_lineage"] == []
    assert plan["glossary_relations"] == []
    assert plan["glossary_relation_types"] == []
    for row in definitions:
        table = actual[row["code"]]
        assert table["displayName"] == row["label"]
        assert row["definition"] in table["description"]
        assert {c["name"]: json.loads(c["description"]) for c in table["columns"]} == row["properties"]
        term = terms[row["code"]]
        assert term["displayName"] == row["label"]
        assert term["description"] == row["definition"]
        assert term["table"] == catalog.fqn(catalog.SERVICE, "mdm", "relationships", row["code"])
        assert {c["name"] for c in table["columns"]} == set(row["properties"])
        for value in row["properties"]["from"] + row["properties"]["to"]:
            shown = catalog._display(value)
            assert shown in table["description"]
    sheets = mapdoc.documents(root)[root / "merge" / "relationships.xlsx"][1]
    assert {row[0] for row in sheets["Relationship types"][1:]} == {r["code"] for r in definitions}


def test_configuration_only_relationship_vocabulary_preserves_dataset_and_pipeline_lineage():
    plan = catalog.plan()
    source = catalog.fqn(catalog.SERVICE, "sources", "sec.company", "sec.company.v1")
    master = catalog.fqn(catalog.SERVICE, "mdm", "master_records", "company")
    assert any(edge["from"] == source and edge["to"] == master for edge in plan["lineage"])
    assert any(edge["inbound"] and edge["table"] == source
               for edge in plan["service_lineage"] if "table" in edge and edge.get("inbound"))
    assert any(edge.get("table") == master for edge in plan["service_lineage"])
    assert not any(".mdm.relationships." in edge["from"] or ".mdm.relationships." in edge["to"]
                   for edge in plan["lineage"])
    assert plan["domain_lineage"] == []
    assert plan["glossary_relations"] == []


def test_relationship_metadata_refuses_a_changed_published_pin(tmp_path):
    root = tmp_path / "rules"
    shutil.copytree(files.ROOT, root)
    shutil.copytree(files.sources_root(), root.parent / "sources")
    pin = files.reference_pin(files.policy(root)["relationships"]["pin"], root)
    path = root / "reference" / "published" / pin["code_set"] / str(pin["version"]) / "canonical.jsonl"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(files.RulesFileError, match="pinned sha256"):
        catalog.plan(root)


@pytest.mark.usefixtures("use_mini_rules")
def test_all_source_workbooks_include_declared_pipeline_steps():
    documents = mapdoc.documents()
    for path in sorted((files.sources_root()).glob("*/source.yaml")):
        body = files.load_source(path)
        sheets = documents[path.with_name("MAPPING.xlsx")][1]
        targets = (body.get("bookkeeping") or {}).get("targets") or {}
        assert {r[0] for r in sheets["Pipeline targets"][1:]} == set(targets)
        assert len(sheets["Pipeline steps"]) - 1 == sum(len(t["steps"]) for t in targets.values())


@pytest.mark.usefixtures("use_mini_rules")
def test_every_dataset_quality_rule_and_declared_link_is_described():
    tables = {catalog.fqn(catalog.SERVICE, "sources", p.parent.name, code): entry["contract"]
              for p in (files.sources_root()).glob("*/source.yaml")
              for code, entry in (files.load_source(p).get("dataset_contracts") or {}).items()}
    planned = catalog.plan()
    actual = {t["databaseSchema"] + "." + catalog.quote(t["name"]): t for t in planned["tables"]}
    for name, contract in tables.items():
        cases = " ".join(case["name"] + " " + case["description"] for case in planned["quality_cases"]
                         if name in case["entityLink"])
        for section in ("checks", "fixes"):
            for rule in (contract.get("quality") or {}).get(section) or []:
                assert rule["id"] in cases


def test_publication_migrates_shared_pipeline_service_to_per_source_services():
    from tests.unit.test_rules_catalog import _Server

    plan = catalog.plan()
    server = _Server(plan)
    legacy = catalog.PIPELINES_SERVICE
    server.pipeline_services[legacy] = {
        "name": legacy, "fullyQualifiedName": legacy, "serviceType": "CustomPipeline",
        "description": "legacy", "id": "legacy-service",
    }
    foreign = "foreign-pipeline-service"
    server.pipeline_services[foreign] = {
        "name": foreign, "fullyQualifiedName": foreign, "serviceType": "CustomPipeline",
        "description": "foreign", "id": "foreign-service",
    }
    foreign_pipeline = catalog.fqn(foreign, "keep")
    server.pipelines[foreign_pipeline] = {
        "name": "keep", "fullyQualifiedName": foreign_pipeline, "service": foreign, "id": "foreign-pipeline",
    }
    status = {"timestamp": 1, "executionStatus": "Failed", "executionId": "bookkeeping-run"}
    for index, pipeline in enumerate(plan["pipelines"]):
        old_fqn = catalog.fqn(legacy, pipeline["name"])
        entity = {**pipeline, "service": legacy, "fullyQualifiedName": old_fqn, "id": f"legacy-{index}"}
        if index == 0:
            entity["pipelineStatus"] = status
        server.pipelines[old_fqn] = entity
    planned_fqns = {catalog.fqn(pipeline["service"], pipeline["name"]): pipeline["name"]
                    for pipeline in plan["pipelines"]}
    for edge in plan["service_lineage"]:
        if "table" not in edge:
            continue
        old_fqn = catalog.fqn(legacy, planned_fqns[edge["pipeline"]])
        server.pipeline_lineage[(old_fqn, edge["table"])] = {"pipeline": old_fqn, "table": edge["table"]}

    publish_error = None
    result = None
    try:
        result = catalog.publish(plan, server)
    except catalog.CatalogError as error:
        publish_error = str(error)
    assert set(service["name"] for service in plan["pipeline_services"]) <= set(server.pipeline_services), \
        f"publisher must create every per-source PipelineService before retiring the old service ({publish_error})"
    assert publish_error is None, f"per-source PipelineService migration should publish: {publish_error}"
    assert result is not None

    assert set(service["name"] for service in plan["pipeline_services"]) <= set(server.pipeline_services)
    assert legacy not in server.pipeline_services
    assert foreign in server.pipeline_services
    assert foreign_pipeline in server.pipelines
    assert not any(name.startswith(legacy + ".") for name in server.pipelines)
    assert result["removed"]["pipeline_services"] == 1
    assert server.pipeline_service_delete_params == [{"recursive": "true", "hardDelete": "true"}]
    first_pipeline = plan["pipelines"][0]
    migrated_fqn = catalog.fqn(first_pipeline["service"], first_pipeline["name"])
    assert server.pipelines[migrated_fqn]["pipelineStatus"] == status
    retirement = server.calls.index(("DELETE", "/services/pipelineServices/legacy-service"))
    lineage_readbacks = [index for index, (method, path) in enumerate(server.calls)
                         if method == "GET" and path.startswith("/lineage/pipeline/name/")]
    assert lineage_readbacks and max(lineage_readbacks) < retirement
    assert result["removed"]["pipelines"] == len(plan["pipelines"])
    assert not any(method == "DELETE" and path.startswith("/services/databaseServices/")
                   for method, path in server.calls)
    repeated = catalog.publish(plan, server)
    assert repeated["removed"]["pipeline_services"] == 0
    assert repeated["removed"]["pipelines"] == 0
    assert server.pipelines[migrated_fqn]["pipelineStatus"] == status


def test_catalog_check_reads_saved_metadata_and_detects_drift_without_writes():
    plan = {"service": {"name": catalog.SERVICE, "serviceType": "CustomDatabase", "description": "invented rules"},
            "databases": [], "schemas": [], "tables": [{"name": "invented", "databaseSchema": catalog.SERVICE + ".db.schema",
                "columns": [{"name": "key", "dataType": "STRING", "description": "invented key"}], "description": "invented table"}],
            "lineage": [],
            "pipeline_services": [{"name": catalog.PIPELINES_SERVICE + "-source-invented",
                                   "serviceType": "CustomPipeline"}],
            "retired_pipeline_service": catalog.PIPELINES_SERVICE,
            "pipelines": [{"name": "invented-flow", "service": catalog.PIPELINES_SERVICE + "-source-invented",
                           "tasks": [{"name": "copy", "taskType": "artifact.copy", "downstreamTasks": []}]}]}
    drift = False
    def call(method, path, body=None, params=None):
        assert method == "GET"
        service_name = plan["pipeline_services"][0]["name"]
        pipeline_name = catalog.fqn(service_name, "invented-flow")
        if path == "/tables":
            return {"data": [{"fullyQualifiedName": catalog.SERVICE + ".db.schema.invented", "id": "table-id"}]}
        if path == "/pipelines":
            return {"data": [{"fullyQualifiedName": pipeline_name, "id": "pipeline-id"}]}
        if path.startswith("/tables/name/"):
            return {**plan["tables"][0], "description": "changed" if drift else "invented table"}
        if path.startswith("/pipelines/name/"):
            assert params == {"fields": "displayName,tasks,pipelineStatus"}
            return {**plan["pipelines"][0], "fullyQualifiedName": pipeline_name}
        if path.startswith("/services/databaseServices/name/"): return plan["service"]
        if path.startswith("/services/pipelineServices/name/"):
            requested = path.removeprefix("/services/pipelineServices/name/")
            return next((service for service in plan["pipeline_services"]
                         if service["name"] == requested), None)
        return {"data": []}
    assert catalog.verify(plan, call)["ok"]
    drift = True
    result = catalog.verify(plan, call)
    assert not result["ok"]
    assert any("description" in difference for difference in result["differences"])


@pytest.mark.parametrize("ok, expected", [(True, 0), (False, 1)])
def test_catalog_check_cli_fails_on_remote_drift(monkeypatch, capsys, ok, expected):
    from argparse import Namespace
    from edgar_warehouse.rules import cli
    monkeypatch.setenv("OPENMETADATA_URL", "http://invented.invalid")
    monkeypatch.setenv("OPENMETADATA_TOKEN", "invented-not-a-credential")
    monkeypatch.setattr(catalog, "plan", lambda root: {})
    checked(monkeypatch, catalog, "connect", lambda *args: None)
    checked(monkeypatch, catalog, "verify", lambda *args, **kw: {"ok": ok, "differences": [] if ok else ["invented drift"]})
    assert cli._catalog(Namespace(action="check", root=str(files.ROOT))) == expected
    assert '"ok"' in capsys.readouterr().out


def test_owned_description_repair_handles_bot_put_preservation_and_keeps_other_metadata():
    body = {"name": "invented", "databaseSchema": catalog.SERVICE + ".db.schema",
            "description": "configured", "columns": [{"name": "key", "dataType": "STRING", "description": "configured key"}]}
    identity = catalog.SERVICE + ".db.schema.invented"
    saved = {**body, "fullyQualifiedName": identity, "id": "owned-id", "description": "old",
             "columns": [{**body["columns"][0], "description": "old key", "tags": ["keep"]}]}
    calls = []
    def call(method, endpoint, request, params=None):
        calls.append((method, endpoint, request))
        if method == "PUT": return saved
        assert endpoint == "/tables/owned-id" and method == "PATCH"
        assert request == [{"op": "add", "path": "/description", "value": "configured"},
                           {"op": "add", "path": "/columns/0/description", "value": "configured key"}]
        return {**saved, "description": "configured", "columns": [{**saved["columns"][0], "description": "configured key"}]}
    result = catalog._upsert(call, "/tables", body)
    assert result["columns"][0]["tags"] == ["keep"]
    assert len(calls) == 2


def test_wrong_entity_identity_is_refused_before_any_description_patch():
    body = {"name": "invented", "databaseSchema": catalog.SERVICE + ".db.schema", "description": "configured"}
    def call(method, endpoint, request, params=None):
        assert method == "PUT"
        return {"id": "foreign-id", "fullyQualifiedName": "other-service.db.schema.invented", "description": "old"}
    with pytest.raises(catalog.CatalogError, match="server named table"):
        catalog._upsert(call, "/tables", body)


def test_a_rules_file_with_the_old_mdm_key_is_refused(tmp_path):
    """The Dataset Contracts section was named `mdm` until ticket 171; an old file says what to rename."""
    from edgar_warehouse.rules import files

    path = tmp_path / "source.yaml"
    path.write_text("source: invented\nmdm: {}\n", encoding="utf-8")
    with pytest.raises(files.RulesFileError, match="now `dataset_contracts`"):
        files.load_source(path)
