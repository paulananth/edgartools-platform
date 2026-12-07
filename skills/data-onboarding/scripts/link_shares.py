"""The share of each Silver link's filled keys that find a master, beside the share the spec declares.

    python skills/data-onboarding/scripts/link_shares.py [--only <text>]   read-only, on the mirror, as the Gold deployer's role

Gold tests that at least the declared share (1.0 when none) resolves; this prints the figure that test will see, so a spec
declares `inclusion` from a measure. Prints counts only. Exit 1 when a link measures below its declared share.
"""
import argparse
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "skills" / "data-platform" / "scripts"))

from edgar_warehouse.gold import views  # noqa: E402


def measure(measures: dict, run) -> list[dict]:
    """One row per link: its test name, filled keys, resolved keys, measured and declared shares. `run(sql)` returns one row (n, found)."""
    rows = []
    for name, (declared, query) in sorted(measures.items()):
        n, found = run(query)
        rows.append({"link": name.removesuffix("_resolves"), "filled": n, "resolved": found,
                     "measured": Decimal(found) / n if n else Decimal(1), "declared": declared,
                     "below": found < declared * n})  # the Gold test's own comparison, exact
    return rows


def render(rows: list[dict]) -> str:
    lines = [f"{'link':60} {'filled':>12} {'resolved':>12} {'measured':>9} {'declared':>9}"]
    lines += [f"{r['link']:60} {r['filled']:>12,} {r['resolved']:>12,} {r['measured']:>9.4f} {r['declared']:>9.4f}"
              + ("  BELOW" if r["below"] else "") for r in rows]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--only", default="", help="measure only the links whose name contains this text")
    args = parser.parse_args(argv)
    import snowflake_deploy as deploy
    measures = {k: v for k, v in views.link_measures().items() if args.only in k}
    with deploy.verified_cursor(deploy.settings(deploy.CONFIG), deploy.role_for("gold")) as cursor:
        rows = measure(measures, lambda sql: tuple(cursor.execute(sql).fetchone().values()))
    print(render(rows))
    return 1 if any(r["below"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
