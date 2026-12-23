"""Profile a data set: python profile_data.py --help (run from this folder, with DuckDB).

    uv run --with duckdb --with pyyaml python profile_data.py run --name <set> \
        --input <part>=<file|folder|zip|db file|env:VARIABLE> ... --out <folder>
    uv run --with duckdb --with pyyaml python profile_data.py compare --approved <approved folder>/findings.yaml \
        --input <part>=<new delivery> ... --out <comparison folder>
    uv run --with duckdb --with pyyaml python profile_data.py approve --findings <folder>/findings.yaml \
        --by <operator> --words "<their exact words>"
    uv run --with duckdb --with pyyaml python profile_data.py catalog --findings <folder>/findings.yaml \
        --out <repo>/sources/<source>/profile.yaml
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import signal
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402

from profiling import catalog, drift, embedded, inputs, report, run  # noqa: E402


def _stop(signum, _frame) -> None:
    raise SystemExit(f"stopped by signal {signum}; working copy removed")


class _work:
    """A private working folder for one run, removed afterwards, even on failure.

    It holds the run's copy of every part (raw values, personal ones included),
    so it never outlives the run and never sits beside the findings.
    """

    def __enter__(self) -> Path:
        self.path = Path(tempfile.mkdtemp(prefix="profiling-"))
        # A stopped run (kill, closed terminal) still cleans up: the signal becomes an exit.
        for sig in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, _stop)
        return self.path

    def __exit__(self, *_exc) -> None:
        shutil.rmtree(self.path, ignore_errors=True)


def profiler_sha256() -> str:
    """sha256 of this profiler's code: a changed rule is a changed profiler."""
    here = Path(__file__).resolve().parent
    total = hashlib.sha256()
    for file in [here / "profile_data.py", *sorted((here / "profiling").glob("*.py"))]:
        total.update(file.name.encode() + b"\0" + file.read_bytes())
    return total.hexdigest()


def profiled_with(sources: dict[str, str], args) -> dict | None:
    """What a run's findings depend on: the profiler, each input's sha256 and the run's settings.
    None for a database input, which has no file to fingerprint and is always profiled again."""
    if any(location.startswith("env:") for location in sources.values()):
        return None
    import duckdb

    located = {name: Path(location).expanduser().resolve() for name, location in sorted(sources.items())}
    # Each input by where it is and what it holds: the findings name its location.
    return {"profiler_sha256": profiler_sha256(), "duckdb": duckdb.__version__,
            "python": ".".join(map(str, sys.version_info[:3])), "name": args.name,
            "inputs": {name: {"location": str(path), "sha256": inputs.digest(path)} for name, path in located.items()},
            "kinds": sorted(k for k in args.entity_types.split(",") if k), "limit_gb": args.limit_gb,
            "sample": args.sample, "seed": args.seed}


def existing(out: Path) -> dict:
    path = out / "findings.yaml"
    return (yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None) or {}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="profile_data.py", description="Profile a data set for the data-profiling skill")
    commands = parser.add_subparsers(dest="command", required=True)
    profile = commands.add_parser("run", help="Profile every input; write findings.yaml and REPORT.md")
    profile.add_argument("--name", required=True, help="the operator's name for the data set")
    profile.add_argument("--input", action="append", required=True, metavar="NAME=LOCATION",
                         help="a file, folder, zip, database file, or env:VARIABLE holding a read-only database address")
    profile.add_argument("--out", required=True, type=Path)
    profile.add_argument("--limit-gb", type=float, default=inputs.DEFAULT_LIMIT / inputs.GB)
    profile.add_argument("--sample", type=int, default=inputs.SAMPLE_RECORDS)
    profile.add_argument("--seed", type=int, default=0)
    profile.add_argument("--entity-types", default="", help="existing master entity types, comma separated")
    profile.add_argument("--again", action="store_true",
                         help="profile even when the findings in --out came from these same inputs and profiler")
    compare = commands.add_parser("compare", help="Profile a new delivery and list its drift from approved findings")
    compare.add_argument("--approved", required=True, type=Path, help="the approved findings.yaml")
    compare.add_argument("--input", action="append", required=True, metavar="NAME=LOCATION")
    compare.add_argument("--out", required=True, type=Path)
    compare.add_argument("--limit-gb", type=float, default=inputs.DEFAULT_LIMIT / inputs.GB)
    compare.add_argument("--seed", type=int, default=0)
    approve = commands.add_parser("approve", help="Record the operator's approval, in their exact words")
    approve.add_argument("--findings", required=True, type=Path)
    approve.add_argument("--by", required=True)
    approve.add_argument("--words", required=True)
    public = commands.add_parser("catalog", help="Write the approved findings' names and counts for the Data Catalog "
                                                  "(sources/<source>/profile.yaml); never a data value")
    public.add_argument("--findings", required=True, type=Path)
    public.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    if args.command == "run":
        sources = dict(item.split("=", 1) for item in args.input)
        # Profile once: findings made from these same inputs by this same profiler are reused, and an
        # approval on them is kept. A changed input or a changed profiler rule profiles again.
        basis, before = profiled_with(sources, args), existing(args.out)
        if not args.again and basis is not None and (before.get("dataset") or {}).get("profiled_with") == basis:
            print(f"reused {args.out / 'findings.yaml'}: the inputs and the profiler are unchanged")
            return 0
        if not args.again and (before.get("approval") or {}).get("status") == "approved":
            raise SystemExit(f"{args.out / 'findings.yaml'} is approved and was made from other inputs, settings or "
                             "profiler: compare the new delivery against it, or profile into another --out "
                             "(--again replaces it and drops the approval)")
        with _work() as work:
            findings = run.profile_inputs(sources, args.name, int(args.limit_gb * inputs.GB), args.sample, args.seed,
                                          tuple(k for k in args.entity_types.split(",") if k), work)
        findings["dataset"]["profiled_with"] = basis
        data, text = report.write(findings, args.out)
        print(f"wrote {data} and {text}")
        return 0
    if args.command == "catalog":
        findings = yaml.safe_load(args.findings.read_text(encoding="utf-8"))
        try:
            body = catalog.summary(findings)
        except ValueError as error:
            raise SystemExit(str(error)) from None
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("# Written by data-profiling `catalog` from approved findings: names and counts only.\n"
                            + yaml.safe_dump(body, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
        print(f"wrote {args.out}: {len(body['parts'])} parts, {len(body['code_sets'])} code sets")
        return 0
    if args.command == "compare":
        approved = yaml.safe_load(args.approved.read_text(encoding="utf-8"))
        if approved["approval"]["status"] != "approved":
            raise SystemExit(f"{args.approved} is not approved: approve it before comparing")
        if args.out.resolve() == args.approved.resolve().parent:
            raise SystemExit(f"{args.out} contains the approved findings {args.approved}; "
                             "choose a separate --out")
        report.read_fingerprints(approved, args.approved.parent)
        sources = dict(item.split("=", 1) for item in args.input)
        # The entities the approved findings carry inside a part stay parts in the new delivery.
        known = tuple(embedded.from_findings(approved))
        with _work() as work:
            new = run.profile_inputs(sources, approved["dataset"]["name"], int(args.limit_gb * inputs.GB),
                                     seed=args.seed, work=work, known=known)
        measured = drift.deliveries(approved, new)
        for m in measured:  # the new findings carry what the second delivery measured
            part = next(p for p in new["parts"] if p["part"] == m["part"])
            part["record_key"]["evidence"]["persistence"] = m["persistence"]
            part["time"]["delivery"], part["time"]["refresh"] = m["delivery"], m["refresh"]
        items = drift.compare(approved, new, measured)
        report.write(new, args.out)
        (args.out / "drift.yaml").write_text(yaml.safe_dump({"approved": str(args.approved), "drift": items,
                                                             "deliveries": measured},
                                                            sort_keys=False, allow_unicode=True), encoding="utf-8")
        print(f"{len(items)} drift items in {args.out / 'drift.yaml'}")
        return 0
    findings = yaml.safe_load(args.findings.read_text(encoding="utf-8"))
    findings["approval"] = {"status": "approved", "approved_by": args.by, "approved_words": args.words,
                            "approved_at": run.now()}
    args.findings.write_text(yaml.safe_dump(findings, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    report_md = args.findings.with_name("REPORT.md")
    if report_md.exists():  # the report says what the findings say
        report_md.write_text(report.markdown(findings), encoding="utf-8")
    print(f"approved {args.findings}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
