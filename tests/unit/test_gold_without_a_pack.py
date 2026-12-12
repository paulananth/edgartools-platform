"""Gold renders from the core's files alone: the platform's silver facts and one view per code set, no pack's object."""

import shutil

import yaml

from edgar_warehouse.gold import views
from edgar_warehouse.rules import files


def test_the_core_alone_renders_the_platform_facts_and_the_code_set_views(tmp_path, monkeypatch):
    repo = files.ROOT.parent
    shutil.copytree(repo / "rules", tmp_path / "rules")
    (tmp_path / "destination" / "gold").mkdir(parents=True)
    shutil.copyfile(repo / "destination" / "gold" / "gold.yaml", tmp_path / "destination" / "gold" / "gold.yaml")
    shutil.copyfile(repo / "destination" / "authorised_data_sharing.yaml",
                    tmp_path / "destination" / "authorised_data_sharing.yaml")
    monkeypatch.setattr(files, "ROOT", tmp_path / "rules")

    models = views.render_models(views.load(tmp_path / "destination" / "gold" / "gold.yaml"))

    core = yaml.safe_load((repo / "destination" / "authorised_data_sharing.yaml").read_text())
    platform = {f"fact_{t['table']}.sql" for t in core["tables"] if t["layer"] == "silver"}
    code_sets = {f"ref_{folder.name.replace('-', '_')}.sql"
                 for folder in (repo / "rules" / "reference" / "published").iterdir() if folder.is_dir()}
    assert platform and code_sets
    assert set(models) == platform | code_sets
