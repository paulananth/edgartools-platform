"""Write an engine catalog whose kinds are an invented list, as the RDM code set it pins."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from bezalel.mdm import catalog
from bezalel.rules import files


def write_catalog(root: Path, body: dict) -> None:
    """`body`'s kinds published under `root` as code set entity-types, version `test`, and the catalog pinning it, in the
    core's file alone."""
    data = "".join(json.dumps({"code": kind, "definition": "Invented.", "properties": {"golden_records": False}})
                   + "\n" for kind in body["kinds"]).encode()
    folder = root / "reference" / "published" / "entity-types" / "test"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "canonical.jsonl").write_bytes(data)
    pinned = {**body, "kinds": {"code_set": "entity-types", "version": "test", "sha256": hashlib.sha256(data).hexdigest()}}
    (root / catalog.RELATIVE).parent.mkdir(parents=True, exist_ok=True)
    (root / catalog.RELATIVE).write_text(files.dumps(pinned))
    for part in files.part_files(root / catalog.RELATIVE)[1:]:
        part.unlink()
