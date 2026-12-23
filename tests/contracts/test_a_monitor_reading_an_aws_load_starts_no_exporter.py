"""`up` starts an exporter on this machine only when Prometheus reads this machine's: the AWS keeper's copy cannot run one."""
import json
import sys
from pathlib import Path

import pytest

from tests.support.patching import checked

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills/load-monitoring/scripts"))

import monitoring  # noqa: E402


@pytest.mark.parametrize("target, starts", [("192.0.2.8:9108", 0), (monitoring.LOCAL_TARGET, 1), ("", 1)])
def test_up_starts_an_exporter_here_only_when_prometheus_reads_this_machine(tmp_path, monkeypatch, target, starts):
    read = json.dumps([{"targets": [target]}]) if target else ""
    checked(monkeypatch, monitoring, "docker", lambda *args, env=None, check=True: read if "cat" in args else "")
    for name in ("preflight", "provision"):
        checked(monkeypatch, monitoring, name, lambda: None)
    checked(monkeypatch, monitoring, "status", lambda: 0)
    checked(monkeypatch, monitoring, "exporter_answer", lambda: "not answering")
    monkeypatch.setattr(monitoring.time, "sleep", lambda seconds: None)
    for name, path in (("PRIVATE", tmp_path / "grafana.env"), ("STATE", tmp_path), ("PID", tmp_path / "exporter.pid")):
        monkeypatch.setattr(monitoring, name, path)
    started = []

    class Exporter:
        pid = 4321

        def __init__(self, command, **options):
            started.append(command)

    monkeypatch.setattr(monitoring.subprocess, "Popen", Exporter)
    assert monitoring.up("ward-load") == 0
    assert len(started) == starts
