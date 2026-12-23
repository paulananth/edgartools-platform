"""A source's files are parsed once however many deliveries a load has: every lane reads them again before it takes work."""
import yaml

import load_jobs
from tests.support.patching import checked


def test_two_subpipelines_of_many_deliveries_parse_each_file_once(tmp_path, monkeypatch):
    source = tmp_path / "clinic"
    source.mkdir()
    (source / "source.yaml").write_text("bookkeeping: {targets: {beds: {run: {facts: [ward]}}}}\n")
    (source / "inputs.yaml").write_text(yaml.safe_dump(
        {"inputs": {f"day-{n}": {"folder": f"clinic/day-{n}", "facts": {"ward": str(n), "other": "x"}} for n in range(30)}}))
    parsed, real = [], yaml.load
    checked(monkeypatch, yaml, "load", lambda stream, Loader: parsed.append(stream) or real(stream, Loader=Loader))
    for name in ("beds-a", "beds-b"):
        held = load_jobs.resolve_input({"name": name, "source": "clinic", "target": "beds", "capture_run": name, "minutes": 1},
                                       tmp_path)
        assert [one["facts"] for one in held["deliveries"][:2]] == [{"ward": "0"}, {"ward": "1"}]
    assert len(parsed) == 2
