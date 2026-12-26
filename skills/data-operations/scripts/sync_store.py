"""Bring the hosted store in step with this checkout before a load: deploy its merge rules and register each silver table
spec the store holds differently, then check again. It runs on the newest `main` only, the commit a load runs.

    python sync_store.py --stores <the hosted stores folder>

The reader login checks, the rules deployer deploys and the deployer registers; each login is read from its own private file
and nothing of it is printed."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import load_jobs  # noqa: E402
import readiness  # noqa: E402

ROOT = HERE.parents[2]


def sync(facts, apply, specs: dict[str, Path]) -> bool:
    """`facts` reads what the store holds behind the commit, `apply` deploys the rules or registers one spec, `specs` names
    each table's spec file in the order to register them. True when the store holds the commit afterwards."""
    behind = facts()
    if behind is None:
        return False
    if not behind["rules_deployed"]:
        apply("rules", readiness.rules_root())
    for table in [name for name in specs if name in behind["other_specs"]]:
        apply("spec", specs[table])
    held = facts()
    return bool(held and held["rules_deployed"] and not held["other_specs"])


def in_build_order(paths: list[Path]) -> dict[str, Path]:
    """Each table's spec file, a build after the specs whose tables it reads."""
    from bezalel.silver_writer import cli, derived

    read = {spec["table"]: (spec, path) for path in paths for spec in [cli.spec_file(path, None)]}
    return {table: read[table][1] for table in derived.build_order({table: spec for table, (spec, _) in read.items()})}


def newest_main() -> bool:
    def git(*arguments):
        return subprocess.run(["git", "-C", str(ROOT), *arguments], capture_output=True, text=True, check=True).stdout.strip()

    git("fetch", "-q", "origin", "main")
    return git("rev-parse", "HEAD") == git("rev-parse", "origin/main") and not git("status", "--porcelain", "--", "arks", "rules", "sources",
                                                                 "destination", "bezalel")


def command(stores: Path, login: str, step: str, *arguments: str) -> None:
    done = subprocess.run([sys.executable, "-c", "import sys; from bezalel.cli import main; sys.exit(main())", *arguments],
                          env={**os.environ, **load_jobs.load_env(stores / login)}, cwd=ROOT, capture_output=True, text=True)
    if done.returncode:  # the output can quote a database address: say only which step failed
        print(f"failed: {step}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stores", type=Path, required=True)
    stores = parser.parse_args().stores
    os.environ.pop("BEZALEL_RULES_ROOT", None)  # the checkout's own rules, never another folder's
    if not newest_main():
        print("not synced: this checkout is not the newest main with its rules unchanged", flush=True)
        return 2
    reader = load_jobs.load_env(stores / "reader.env")
    specs = in_build_order(readiness.silver_specs(readiness.rules_root()))

    def apply(what: str, path: Path) -> None:
        print(f"{what}: {Path(path).name}", flush=True)
        if what == "rules":
            command(stores, "rules-deployer.env", "deploy the merge rules", "rules", "deploy", "--root", str(path))
        else:
            command(stores, "deployer.env", f"register {Path(path).name}", "silver", "register", str(path), "--runtime-role", "silver_runtime")

    ok = sync(lambda: readiness.commit_facts(reader), apply, specs)
    print("in step with the commit" if ok else "STILL BEHIND: the load would be refused", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
