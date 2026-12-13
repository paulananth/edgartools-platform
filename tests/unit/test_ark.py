"""An ark installs into a rules folder with one command, and is removed by the files it recorded."""

import pytest
import yaml

from edgar_warehouse import ark


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def home(tmp_path):
    write(tmp_path / "install" / "rules" / "merge" / "policy.yaml", "version: 1\n")
    write(tmp_path / "install" / "sources" / "providers.yaml", "providers: {}\n")
    write(tmp_path / "arks" / "finance" / "ark.yaml", "name: finance\nversion: 1\nlayer: domain\nneeds: []\n")
    write(tmp_path / "arks" / "finance" / "rules" / "merge" / "kinds" / "company.yaml", "fields: {}\n")
    write(tmp_path / "arks" / "invented" / "ark.yaml", "name: invented\nversion: 2\nlayer: source\nneeds: [finance]\n")
    write(tmp_path / "arks" / "invented" / "sources" / "invented.one" / "source.yaml", "source: invented.one\n")
    write(tmp_path / "arks" / "invented" / "sources" / "providers.invented.yaml", "providers: {invented: {}}\n")
    write(tmp_path / "arks" / "invented" / "destination" / "gold" / "gold.invented.yaml", "objects: []\n")
    return tmp_path


def installed(home):
    return {path.relative_to(home / "install").as_posix() for path in (home / "install").rglob("*") if path.is_file()}


def test_an_ark_is_copied_in_and_recorded(home):
    rules = home / "install" / "rules"

    ark.install(home / "arks" / "finance", rules)
    ark.install(home / "arks" / "invented", rules)

    assert installed(home) == {"rules/merge/policy.yaml", "sources/providers.yaml", "rules/arks.yaml",
                               "rules/merge/kinds/company.yaml", "sources/invented.one/source.yaml",
                               "sources/providers.invented.yaml", "destination/gold/gold.invented.yaml"}
    assert yaml.safe_load((rules / "arks.yaml").read_text())["arks"]["invented"] == {
        "version": 2, "layer": "source", "needs": ["finance"],
        "files": ["destination/gold/gold.invented.yaml", "sources/invented.one/source.yaml",
                  "sources/providers.invented.yaml"]}


def test_remove_takes_out_exactly_the_recorded_files(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)
    ark.install(home / "arks" / "invented", rules)

    ark.remove("invented", rules)

    assert installed(home) == {"rules/merge/policy.yaml", "sources/providers.yaml", "rules/arks.yaml",
                               "rules/merge/kinds/company.yaml"}
    assert not (home / "install" / "sources" / "invented.one").exists()
    assert not (home / "install" / "destination").exists()
    assert set(yaml.safe_load((rules / "arks.yaml").read_text())["arks"]) == {"finance"}


def test_a_source_ark_without_its_domain_ark_is_refused(home):
    with pytest.raises(ark.ArkError, match="needs finance"):
        ark.install(home / "arks" / "invented", home / "install" / "rules")
    assert installed(home) == {"rules/merge/policy.yaml", "sources/providers.yaml"}


def test_a_file_already_there_is_refused_and_nothing_is_written(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)
    write(home / "install" / "sources" / "providers.invented.yaml", "providers: {}\n")
    before = installed(home)

    with pytest.raises(ark.ArkError, match="sources/providers.invented.yaml exists"):
        ark.install(home / "arks" / "invented", rules)
    assert installed(home) == before


def test_an_ark_installed_twice_is_refused(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)

    with pytest.raises(ark.ArkError, match="finance is installed"):
        ark.install(home / "arks" / "finance", rules)


def test_a_file_outside_the_install_folders_is_refused(home):
    write(home / "arks" / "finance" / "notes.txt", "")

    with pytest.raises(ark.ArkError, match="notes.txt"):
        ark.install(home / "arks" / "finance", home / "install" / "rules")


def test_an_arks_skills_are_read_where_they_are_and_never_installed(home):
    write(home / "arks" / "finance" / "skills" / "invented-skill" / "SKILL.md", "---\nname: invented-skill\n---\n")

    ark.install(home / "arks" / "finance", home / "install" / "rules")

    assert installed(home) == {"rules/merge/policy.yaml", "sources/providers.yaml", "rules/arks.yaml",
                               "rules/merge/kinds/company.yaml"}


def test_a_file_named_skills_is_refused(home):
    write(home / "arks" / "finance" / "skills", "")

    with pytest.raises(ark.ArkError, match="skills sits outside"):
        ark.install(home / "arks" / "finance", home / "install" / "rules")


def test_an_ark_another_needs_and_an_unknown_ark_are_not_removed(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)
    ark.install(home / "arks" / "invented", rules)

    with pytest.raises(ark.ArkError, match="invented needs finance"):
        ark.remove("finance", rules)
    with pytest.raises(ark.ArkError, match="no ark named other"):
        ark.remove("other", rules)
    assert (rules / "merge" / "kinds" / "company.yaml").exists()


def test_a_link_in_an_ark_is_refused(home):
    (home / "arks" / "finance" / "rules" / "linked.yaml").symlink_to(home / "install" / "sources" / "providers.yaml")

    with pytest.raises(ark.ArkError, match="linked.yaml is a link"):
        ark.install(home / "arks" / "finance", home / "install" / "rules")
    assert not (home / "install" / "rules" / "merge" / "kinds").exists()


def test_an_ark_needs_domain_arks_only(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)
    ark.install(home / "arks" / "invented", rules)
    write(home / "arks" / "other" / "ark.yaml", "name: other\nversion: 1\nlayer: source\nneeds: [invented]\n")
    write(home / "arks" / "other" / "sources" / "other.one" / "source.yaml", "source: other.one\n")

    with pytest.raises(ark.ArkError, match="invented, which is a source ark"):
        ark.install(home / "arks" / "other", rules)


def test_an_ark_cannot_overwrite_the_record(home):
    write(home / "arks" / "finance" / "rules" / "arks.yaml", "arks: {}\n")

    with pytest.raises(ark.ArkError, match="record of installed arks"):
        ark.install(home / "arks" / "finance", home / "install" / "rules")


@pytest.fixture
def checkout(home):
    """A checkout: the core in rules/, sources/ and destination/, its arks under arks/, no install yet."""
    for top in ("rules", "sources"):
        (home / "install" / top).rename(home / top)
    (home / "install").rmdir()
    return home


def test_assemble_installs_the_core_and_every_ark_each_after_the_arks_it_needs(checkout):
    report = ark.assemble(checkout, checkout / "install")

    assert report["arks"] == ["finance", "invented"]
    assert installed(checkout) == {"rules/merge/policy.yaml", "sources/providers.yaml", "rules/arks.yaml",
                                   "rules/merge/kinds/company.yaml", "sources/invented.one/source.yaml",
                                   "sources/providers.invented.yaml", "destination/gold/gold.invented.yaml"}
    assert (checkout / "rules" / "merge" / "policy.yaml").is_file()  # the core stays where it is


def test_assemble_again_replaces_the_install(checkout):
    ark.assemble(checkout, checkout / "install")
    (checkout / "arks" / "invented" / "sources" / "providers.invented.yaml").unlink()

    ark.assemble(checkout, checkout / "install")

    assert "sources/providers.invented.yaml" not in installed(checkout)
    assert [p.name for p in checkout.iterdir() if p.name.startswith("install")] == ["install"]


def test_a_refused_ark_leaves_the_install_as_it_was(checkout):
    ark.assemble(checkout, checkout / "install")
    before = installed(checkout)
    write(checkout / "arks" / "invented" / "rules" / "merge" / "policy.yaml", "version: 2\n")  # the core's file

    with pytest.raises(ark.ArkError, match="exists"):
        ark.assemble(checkout, checkout / "install")

    assert installed(checkout) == before
    assert [p.name for p in checkout.iterdir() if p.name.startswith("install")] == ["install"]


@pytest.mark.parametrize("change, refusal", [
    ("name: other\nversion: 1\nlayer: domain\nneeds: []\n", "not its folder"),
    ("name: finance\nversion: 1\nlayer: domain\nneeds: [invented]\n", "need each other"),
])
def test_assemble_refuses_an_ark_misnamed_or_needing_in_a_circle(checkout, change, refusal):
    write(checkout / "arks" / "finance" / "ark.yaml", change)

    with pytest.raises(ark.ArkError, match=refusal):
        ark.assemble(checkout, checkout / "install")

    assert not (checkout / "install").exists()


def test_origin_names_the_checkout_file_an_installed_file_came_from(checkout):
    install = checkout / "install"
    ark.assemble(checkout, install)

    assert ark.origin(install / "rules/merge/kinds/company.yaml", install, checkout) == (
        checkout / "arks/finance/rules/merge/kinds/company.yaml")
    assert ark.origin(install / "sources/invented.one/MAPPING.xlsx", install, checkout) == (
        checkout / "arks/invented/sources/invented.one/MAPPING.xlsx")  # a new file beside the ark's own
    assert ark.origin(install / "rules/merge/policy.yaml", install, checkout) == checkout / "rules/merge/policy.yaml"


def test_origin_refuses_a_new_file_in_a_folder_two_arks_share(checkout):
    install = checkout / "install"
    write(checkout / "arks" / "finance" / "sources" / "providers.finance.yaml", "providers: {}\n")
    ark.assemble(checkout, install)

    with pytest.raises(ark.ArkError, match="no one ark owns it"):
        ark.origin(install / "sources" / "providers.new.yaml", install, checkout)


def test_a_checkout_with_no_install_refuses_every_command_but_ark(tmp_path):
    import os
    import shutil
    import subprocess
    import sys

    from edgar_warehouse.rules import files

    shutil.copytree(files.CHECKOUT / "edgar_warehouse", tmp_path / "edgar_warehouse",
                    ignore=shutil.ignore_patterns("__pycache__", "bundle_data"))
    main = [sys.executable, "-c", "import sys; from edgar_warehouse.cli import main; sys.exit(main())"]
    env = {key: value for key, value in os.environ.items() if key != "EDGAR_RULES_ROOT"}
    env["PYTHONPATH"] = str(tmp_path)

    refused = subprocess.run([*main, "rules", "check"], env=env, cwd=tmp_path, capture_output=True, text=True,
                             timeout=60)
    assert refused.returncode == 2 and "run `edgar-warehouse ark assemble`" in refused.stderr

    named = subprocess.run([*main, "rules", "check"], env={**env, "EDGAR_RULES_ROOT": str(tmp_path / "absent")},
                           cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert named.returncode == 2 and "(EDGAR_RULES_ROOT)" in named.stderr

    built = subprocess.run([*main, "ark", "assemble"], env=env, cwd=tmp_path, capture_output=True, text=True,
                           timeout=60)
    assert built.returncode == 0 and (tmp_path / "install" / "rules").is_dir()


def test_assemble_puts_the_glossary_beside_the_rules(checkout):
    write(checkout / "CONTEXT.md", "# Invented glossary\n")

    ark.assemble(checkout, checkout / "install")

    assert (checkout / "install" / "CONTEXT.md").read_text() == "# Invented glossary\n"


def test_an_unchanged_assemble_leaves_the_install_in_place(checkout):
    ark.assemble(checkout, checkout / "install")
    before = (checkout / "install").stat().st_ino

    ark.assemble(checkout, checkout / "install")

    assert (checkout / "install").stat().st_ino == before


def test_the_checkout_assembled_with_no_ark_is_its_own_core(tmp_path):
    from edgar_warehouse.rules import files

    if list((files.CHECKOUT / "arks").glob("*/ark.yaml")):
        pytest.skip("the checkout carries an ark")
    ark.assemble(files.CHECKOUT, tmp_path / "install")

    for top in ark.FOLDERS:
        core = {p.relative_to(files.CHECKOUT / top): p.read_bytes() for p in (files.CHECKOUT / top).rglob("*") if p.is_file()}
        built = {p.relative_to(tmp_path / "install" / top): p.read_bytes()
                 for p in (tmp_path / "install" / top).rglob("*") if p.is_file()}
        assert built == core, top
