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


def test_a_pack_is_copied_in_and_recorded(home):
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


def test_a_source_pack_without_its_domain_pack_is_refused(home):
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


def test_a_pack_installed_twice_is_refused(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)

    with pytest.raises(ark.ArkError, match="finance is installed"):
        ark.install(home / "arks" / "finance", rules)


def test_a_file_outside_the_install_folders_is_refused(home):
    write(home / "arks" / "finance" / "notes.txt", "")

    with pytest.raises(ark.ArkError, match="notes.txt"):
        ark.install(home / "arks" / "finance", home / "install" / "rules")


def test_a_pack_another_needs_and_an_unknown_pack_are_not_removed(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)
    ark.install(home / "arks" / "invented", rules)

    with pytest.raises(ark.ArkError, match="invented needs finance"):
        ark.remove("finance", rules)
    with pytest.raises(ark.ArkError, match="no ark named other"):
        ark.remove("other", rules)
    assert (rules / "merge" / "kinds" / "company.yaml").exists()


def test_a_link_in_a_pack_is_refused(home):
    (home / "arks" / "finance" / "rules" / "linked.yaml").symlink_to(home / "install" / "sources" / "providers.yaml")

    with pytest.raises(ark.ArkError, match="linked.yaml is a link"):
        ark.install(home / "arks" / "finance", home / "install" / "rules")
    assert not (home / "install" / "rules" / "merge" / "kinds").exists()


def test_a_pack_needs_domain_packs_only(home):
    rules = home / "install" / "rules"
    ark.install(home / "arks" / "finance", rules)
    ark.install(home / "arks" / "invented", rules)
    write(home / "arks" / "other" / "ark.yaml", "name: other\nversion: 1\nlayer: source\nneeds: [invented]\n")
    write(home / "arks" / "other" / "sources" / "other.one" / "source.yaml", "source: other.one\n")

    with pytest.raises(ark.ArkError, match="invented, which is a source ark"):
        ark.install(home / "arks" / "other", rules)


def test_a_pack_cannot_overwrite_the_record(home):
    write(home / "arks" / "finance" / "rules" / "arks.yaml", "arks: {}\n")

    with pytest.raises(ark.ArkError, match="record of installed arks"):
        ark.install(home / "arks" / "finance", home / "install" / "rules")
