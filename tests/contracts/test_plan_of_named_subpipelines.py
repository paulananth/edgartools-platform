"""A plan of named subpipelines plans only those, in every lane, however many subpipelines the load jobs file holds."""

import json
import subprocess
import sys
from pathlib import Path

import activity_worker

ROOT = Path(__file__).resolve().parents[2]


def test_a_lane_of_a_named_plan_is_told_the_names():
    argv = activity_worker.command({"action": "lane", "lane": "3", "plan": True, "steps": ["company", "person"]})
    assert argv[argv.index("--subpipelines") + 1] == "company,person"


def test_a_load_without_a_plan_or_names_passes_no_names():
    assert "--subpipelines" not in activity_worker.command({"action": "lane", "lane": "3", "plan": True})
    assert "--subpipelines" not in activity_worker.command({"action": "lane", "lane": "3", "plan": False, "steps": ["company"]})


def test_the_state_machine_hands_the_names_to_each_lane():
    machine = json.loads((ROOT / "infra/load-pipeline/state-machine.asl.json").read_text())["States"]
    assert machine["Run lanes"]["Parameters"]["steps.$"] == "$.lanes.steps"
    assert machine["Run lanes"]["Iterator"]["States"]["Lane"]["Parameters"]["steps.$"] == "$.steps"
    assert all(machine[name]["ResultSelector"]["steps.$"] == "$.steps" for name in ("Lanes", "Lanes named"))


def test_a_plan_of_one_named_subpipeline_plans_one(monkeypatch, capsys):
    planned = []
    monkeypatch.setattr(load_jobs_module(), "load_env", lambda path: {})
    monkeypatch.setattr(load_jobs_module(), "plan", lambda subpipeline, env: planned.append(subpipeline["name"]) or "ok")
    monkeypatch.setattr(sys, "argv", ["load_jobs.py", "--plan", "--subpipelines", "company"])
    assert load_jobs_module().main() == 0
    assert planned == ["company"]


def load_jobs_module():
    import load_jobs
    return load_jobs


def test_a_plan_says_whether_each_delivery_folder_is_there_and_reads_nothing_else(tmp_path, monkeypatch):
    import capture_folders

    (tmp_path / "held").mkdir()
    (tmp_path / "held" / capture_folders.RECEIPTS).write_text("")
    (tmp_path / "bare").mkdir()
    module = load_jobs_module()
    monkeypatch.setattr(module, "CAPTURES", str(tmp_path))
    monkeypatch.setattr(module.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("a plan starts no process")))
    assert module.plan({"name": "x", "deliveries": [{"capture": "held"}, {"capture": "bare"}]}, {}) == "capture folder found; capture folder missing"


def test_a_daily_plan_says_whether_todays_folder_is_there(tmp_path, monkeypatch):
    import capture_folders
    from datetime import datetime

    for name in ("daily-20261203", "daily-20261204"):
        (tmp_path / name).mkdir()
        (tmp_path / name / capture_folders.RECEIPTS).write_text("")
    module = load_jobs_module()
    monkeypatch.setattr(module, "CAPTURES", str(tmp_path))
    subpipeline = {"name": "x", "deliveries": [{"delivery": "daily-20261203", "capture": "daily-20261203"},
                                                {"delivery": "daily-20261204", "capture": "daily-20261204"}]}
    assert module.plan(subpipeline, {}, today=datetime(2026, 12, 4, 9)).endswith("today's folder (20261204): found")
    assert module.plan(subpipeline, {}, today=datetime(2026, 12, 5, 9)).endswith("today's folder (20261205): missing, the latest is 20261204")
    assert "today" not in module.plan({"name": "q", "deliveries": [{"delivery": "named-20261204", "capture": "daily-20261204"}]}, {})
