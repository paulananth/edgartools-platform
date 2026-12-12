"""A pack installs into a rules folder with one command, and is removed by the files it recorded."""

import pytest
import yaml

from edgar_warehouse import pack


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def home(tmp_path):
    write(tmp_path / "install" / "rules" / "merge" / "policy.yaml", "version: 1\n")
    write(tmp_path / "install" / "sources" / "providers.yaml", "providers: {}\n")
    write(tmp_path / "packs" / "finance" / "pack.yaml", "name: finance\nversion: 1\nlayer: domain\nneeds: []\n")
    write(tmp_path / "packs" / "finance" / "rules" / "merge" / "kinds" / "company.yaml", "fields: {}\n")
    write(tmp_path / "packs" / "invented" / "pack.yaml", "name: invented\nversion: 2\nlayer: source\nneeds: [finance]\n")
    write(tmp_path / "packs" / "invented" / "sources" / "invented.one" / "source.yaml", "source: invented.one\n")
    write(tmp_path / "packs" / "invented" / "sources" / "providers.invented.yaml", "providers: {invented: {}}\n")
    write(tmp_path / "packs" / "invented" / "destination" / "gold" / "gold.invented.yaml", "objects: []\n")
    return tmp_path


def installed(home):
    return {path.relative_to(home / "install").as_posix() for path in (home / "install").rglob("*") if path.is_file()}


def test_a_pack_is_copied_in_and_recorded(home):
    rules = home / "install" / "rules"

    pack.install(home / "packs" / "finance", rules)
    pack.install(home / "packs" / "invented", rules)

    assert installed(home) == {"rules/merge/policy.yaml", "sources/providers.yaml", "rules/packs.yaml",
                               "rules/merge/kinds/company.yaml", "sources/invented.one/source.yaml",
                               "sources/providers.invented.yaml", "destination/gold/gold.invented.yaml"}
    assert yaml.safe_load((rules / "packs.yaml").read_text())["packs"]["invented"] == {
        "version": 2, "layer": "source", "needs": ["finance"],
        "files": ["destination/gold/gold.invented.yaml", "sources/invented.one/source.yaml",
                  "sources/providers.invented.yaml"]}


def test_remove_takes_out_exactly_the_recorded_files(home):
    rules = home / "install" / "rules"
    pack.install(home / "packs" / "finance", rules)
    pack.install(home / "packs" / "invented", rules)

    pack.remove("invented", rules)

    assert installed(home) == {"rules/merge/policy.yaml", "sources/providers.yaml", "rules/packs.yaml",
                               "rules/merge/kinds/company.yaml"}
    assert not (home / "install" / "sources" / "invented.one").exists()
    assert not (home / "install" / "destination").exists()
    assert set(yaml.safe_load((rules / "packs.yaml").read_text())["packs"]) == {"finance"}


def test_a_source_pack_without_its_domain_pack_is_refused(home):
    with pytest.raises(pack.PackError, match="needs finance"):
        pack.install(home / "packs" / "invented", home / "install" / "rules")
    assert installed(home) == {"rules/merge/policy.yaml", "sources/providers.yaml"}


def test_a_file_already_there_is_refused_and_nothing_is_written(home):
    rules = home / "install" / "rules"
    pack.install(home / "packs" / "finance", rules)
    write(home / "install" / "sources" / "providers.invented.yaml", "providers: {}\n")
    before = installed(home)

    with pytest.raises(pack.PackError, match="sources/providers.invented.yaml exists"):
        pack.install(home / "packs" / "invented", rules)
    assert installed(home) == before


def test_a_pack_installed_twice_is_refused(home):
    rules = home / "install" / "rules"
    pack.install(home / "packs" / "finance", rules)

    with pytest.raises(pack.PackError, match="finance is installed"):
        pack.install(home / "packs" / "finance", rules)


def test_a_file_outside_the_install_folders_is_refused(home):
    write(home / "packs" / "finance" / "notes.txt", "")

    with pytest.raises(pack.PackError, match="notes.txt"):
        pack.install(home / "packs" / "finance", home / "install" / "rules")


def test_a_pack_another_needs_and_an_unknown_pack_are_not_removed(home):
    rules = home / "install" / "rules"
    pack.install(home / "packs" / "finance", rules)
    pack.install(home / "packs" / "invented", rules)

    with pytest.raises(pack.PackError, match="invented needs finance"):
        pack.remove("finance", rules)
    with pytest.raises(pack.PackError, match="no pack named other"):
        pack.remove("other", rules)
    assert (rules / "merge" / "kinds" / "company.yaml").exists()


def test_a_link_in_a_pack_is_refused(home):
    (home / "packs" / "finance" / "rules" / "linked.yaml").symlink_to(home / "install" / "sources" / "providers.yaml")

    with pytest.raises(pack.PackError, match="linked.yaml is a link"):
        pack.install(home / "packs" / "finance", home / "install" / "rules")
    assert not (home / "install" / "rules" / "merge" / "kinds").exists()


def test_a_pack_needs_domain_packs_only(home):
    rules = home / "install" / "rules"
    pack.install(home / "packs" / "finance", rules)
    pack.install(home / "packs" / "invented", rules)
    write(home / "packs" / "other" / "pack.yaml", "name: other\nversion: 1\nlayer: source\nneeds: [invented]\n")
    write(home / "packs" / "other" / "sources" / "other.one" / "source.yaml", "source: other.one\n")

    with pytest.raises(pack.PackError, match="invented, which is a source pack"):
        pack.install(home / "packs" / "other", rules)


def test_a_pack_cannot_overwrite_the_record(home):
    write(home / "packs" / "finance" / "rules" / "packs.yaml", "packs: {}\n")

    with pytest.raises(pack.PackError, match="record of installed packs"):
        pack.install(home / "packs" / "finance", home / "install" / "rules")
