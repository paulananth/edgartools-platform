"""A run's documents are addressed where the task wrote them; the reader maps that address to where they were kept."""

from __future__ import annotations

import io

from edgar_warehouse.bookkeeping.clean.artifacts import Artifacts


class Bucket:
    def __init__(self, objects):
        self.objects, self.asked = objects, []

    def get_object(self, Bucket, Key):  # noqa: N803 the client's own argument names
        self.asked.append((Bucket, Key))
        body = self.objects[(Bucket, Key)]
        return {"Body": io.BytesIO(body), "ContentLength": len(body)}


def test_a_document_addressed_on_the_task_disk_is_read_from_the_prefix_the_task_kept_it_under(monkeypatch):
    monkeypatch.setenv("BOOKKEEPING_ARTIFACT_MAP", "file:///data/manifests=s3://invented-bucket/load/manifests")
    bucket = Bucket({("invented-bucket", "load/manifests/load/src/target/report.json"): b"{}"})
    assert Artifacts(bucket).read("file:///data/manifests/load/src/target/report.json") == b"{}"
    assert bucket.asked == [("invented-bucket", "load/manifests/load/src/target/report.json")]


def test_an_address_the_map_does_not_name_is_read_where_it_says(monkeypatch, tmp_path):
    monkeypatch.setenv("BOOKKEEPING_ARTIFACT_MAP", "file:///data/manifests=s3://invented-bucket/load/manifests")
    (tmp_path / "held.json").write_bytes(b"[]")
    assert Artifacts(Bucket({})).read((tmp_path / "held.json").as_uri()) == b"[]"
