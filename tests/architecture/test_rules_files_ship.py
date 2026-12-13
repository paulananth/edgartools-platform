"""The image carries the core and its arks, assembled into `install/`: production loads its MDM rules from there."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_the_build_context_keeps_the_rules_folder():
    ignored = {
        line.strip().rstrip("/")
        for line in (ROOT / ".dockerignore").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }
    assert not ignored & {f"{folder}{suffix}" for folder in ("rules", "sources", "destination", "arks")
                          for suffix in ("", "/*", "/**")}


def test_the_rules_package_finds_the_folder_the_image_copies():
    from bezalel.rules import files

    assert files.ROOT == ROOT / "install" / "rules"
    assert (files.ROOT / "merge" / "policy.yaml").is_file()


def test_every_path_an_image_copies_exists():
    # A COPY of a path that does not exist fails the build, which CI runs only after a merge.
    for dockerfile in sorted(ROOT.glob("Dockerfile*")):
        for line in dockerfile.read_text().splitlines():
            words = line.split()
            if not words or words[0] != "COPY" or any(w.startswith("--from") for w in words):
                continue
            for source in [w for w in words[1:-1] if not w.startswith("--")]:
                assert (ROOT / source).exists(), f"{dockerfile.name} copies {source}, which does not exist"
