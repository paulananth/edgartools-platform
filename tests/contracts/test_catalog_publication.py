"""Publish an invented source's catalog and verify its configured output by readback."""

from copy import deepcopy
from urllib.parse import unquote

from edgar_warehouse.rules import catalog, files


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
