"""AutoOntology's address and the reader login are given to every script that reaches them, never assumed: a script
given neither stops and names what is missing."""
import importlib.util
import subprocess
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = {"feed": "skills/auto-ontology/scripts/catalog-feed-apply.py",
           "mcp": "skills/auto-ontology/scripts/mcp-server.py",
           "views": "skills/semantic-views/scripts/semantic_views.py"}
WORDS = {"feed": ["status", "--schema", "invented"], "mcp": ["check"],
         "views": ["check", "--auto-env", "invented.env", "--reader-env", "invented.env"]}


def loaded(name):
    spec = importlib.util.spec_from_file_location(f"given_{name}", ROOT / SCRIPTS[name])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", sorted(SCRIPTS))
def test_a_script_given_no_address_stops_and_names_it(name, monkeypatch, capsys):
    monkeypatch.delenv("AUTO_ONTOLOGY_URL", raising=False)
    with pytest.raises(SystemExit) as stopped:
        loaded(name).main(WORDS[name])
    assert stopped.value.code == 2
    assert "AUTO_ONTOLOGY_URL" in capsys.readouterr().err


def test_the_address_set_is_the_one_the_feed_reaches(monkeypatch):
    monkeypatch.setenv("AUTO_ONTOLOGY_URL", "http://invented.test:4000")
    feed, reached = loaded("feed"), []

    def site(url, token=None):
        reached.append(url)
        raise SystemExit(0)
    monkeypatch.setattr(feed, "TOKEN", ROOT / "pyproject.toml")  # any file: the token's text is never sent here
    monkeypatch.setattr(feed, "Site", site)
    with pytest.raises(SystemExit):
        feed.main(WORDS["feed"])
    assert reached == ["http://invented.test:4000"]


def test_the_address_set_is_the_one_the_mcp_check_reaches(monkeypatch):
    monkeypatch.setenv("AUTO_ONTOLOGY_URL", "http://invented.test:4000")
    mcp, reached = loaded("mcp"), []
    monkeypatch.setattr(mcp, "faults", lambda public, url: reached.append(url) or [])
    monkeypatch.setattr(mcp, "SERVICE", types.SimpleNamespace(running=lambda: True))
    mcp.main(WORDS["mcp"])
    assert reached == ["http://invented.test:4000"]


@pytest.mark.parametrize("command", ["init", "stop"])
def test_the_mcp_commands_that_reach_no_address_run_without_one(command, monkeypatch):
    monkeypatch.delenv("AUTO_ONTOLOGY_URL", raising=False)
    mcp, ran = loaded("mcp"), []
    monkeypatch.setattr(mcp, "init", lambda args: ran.append(command))
    monkeypatch.setattr(mcp, "SERVICE", types.SimpleNamespace(stop=lambda: ran.append(command)))
    mcp.main([command])
    assert ran == [command]


def test_the_view_check_given_no_reader_login_stops_and_names_it(monkeypatch, capsys):
    monkeypatch.setenv("AUTO_ONTOLOGY_URL", "http://invented.test:4000")
    with pytest.raises(SystemExit) as stopped:
        loaded("views").main(["check", "--auto-env", "invented.env"])
    assert stopped.value.code == 2
    assert "--reader-env" in capsys.readouterr().err


def test_the_catalog_services_stop_when_auto_ontology_is_not_placed(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "CONFIG_HOME": str(tmp_path)}
    ran = subprocess.run(["bash", str(ROOT / "infra/scripts/catalog-services.sh"), "sync-auto"], env=env,
                         capture_output=True, text=True)
    assert ran.returncode == 2
    assert "AUTO_ONTOLOGY_DIR" in ran.stderr
