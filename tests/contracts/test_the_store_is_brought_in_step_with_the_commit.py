"""Before a hosted load the store is brought in step with the commit, and the check reads the commit, never an assembled
copy of the rules left from an earlier one."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "data-operations" / "scripts"))

import readiness  # noqa: E402
import sync_store  # noqa: E402


def test_the_check_reads_the_checkout_s_specs_not_an_earlier_assembled_copy(tmp_path, monkeypatch):
    for top, text in (("arks/ward/sources/stay", "new words"), ("install/sources/stay", "old words")):
        (tmp_path / top).mkdir(parents=True)
        (tmp_path / top / "silver-stay.yaml").write_text(f"table: stay\ndefinition: {text}\n")
    (tmp_path / "arks/ward/ark.yaml").write_text("name: ward\nversion: 1\nlayer: domain\n")
    monkeypatch.delenv("BEZALEL_RULES_ROOT", raising=False)
    monkeypatch.setattr(readiness, "REPO", tmp_path)

    specs = {path.parent.name: path.read_text() for path in readiness.silver_specs(readiness.rules_root())}

    assert "new words" in specs["stay"]


def run_sync(facts):
    ran, answers = [], iter(facts)
    ok = sync_store.sync(lambda: next(answers), lambda what, path: ran.append((what, Path(path).name)),
                         {"stay": Path("silver-stay.yaml"), "bed": Path("silver-bed.yaml")})
    return ok, ran


def test_only_what_is_behind_is_deployed_and_registered():
    behind = {"rules_deployed": False, "other_specs": ["stay"]}
    held = {"rules_deployed": True, "other_specs": []}
    assert run_sync([behind, held]) == (True, [("rules", "rules"), ("spec", "silver-stay.yaml")])
    assert run_sync([held, held]) == (True, [])


def test_a_store_still_behind_after_the_sync_fails():
    behind = {"rules_deployed": True, "other_specs": ["stay"]}
    assert run_sync([behind, behind])[0] is False


def test_a_store_that_cannot_be_read_is_not_synced():
    assert run_sync([None]) == (False, [])


def test_a_build_is_registered_after_the_spec_whose_table_it_reads(tmp_path):
    (tmp_path / "silver-a_total.json").write_text('{"table": "a_total", "build": {"reads": ["z_part"]}}')
    (tmp_path / "silver-z_part.json").write_text('{"table": "z_part"}')

    specs = sync_store.in_build_order([tmp_path / "silver-a_total.json", tmp_path / "silver-z_part.json"])

    ran = []
    behind = {"rules_deployed": True, "other_specs": ["a_total", "z_part"]}
    answers = iter([behind, {"rules_deployed": True, "other_specs": []}])
    sync_store.sync(lambda: next(answers), lambda what, path: ran.append(Path(path).name), specs)
    assert ran == ["silver-z_part.json", "silver-a_total.json"]
