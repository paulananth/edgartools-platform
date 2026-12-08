"""Check each filed stock-split ratio against the filer's own share counts, over captured company facts. Prints counts only.

    python profile_splits.py <captures>/company-facts <out.json (stays on the machine)>
"""
import collections
import datetime as dt
import glob
import json
import multiprocessing
import os
import sys

RATIOS = ("StockholdersEquityNoteStockSplitConversionRatio1", "StockholdersEquityNoteStockSplitConversionRatio")
SHARES = ("WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic",
          "CommonStockSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
          "EntityCommonStockSharesOutstanding", "NumberOfSharesOutstanding", "AdjustedWeightedAverageShares")
CLEAN = [1.5, *range(2, 11), 12, 15, 20, 25, 30, 40, 50]
CLEAN += [1 / n for n in CLEAN]
SAME_EVENT_DAYS = 200


def day(text):
    return dt.date.fromisoformat(text)


def near(a, b, tolerance=0.02):
    return b != 0 and abs(a / b - 1) <= tolerance


def company(path):
    with open(path, "rb") as handle:
        facts = json.load(handle).get("facts", {})
    tagged, copies = [], collections.defaultdict(list)
    for concepts in facts.values():
        for name, body in concepts.items():
            for unit, rows in body.get("units", {}).items():
                if name in RATIOS:
                    tagged += [(float(r["val"]), day(r["end"]), day(r["filed"])) for r in rows]
                elif name in SHARES and unit == "shares":
                    for r in rows:
                        if r["val"]:
                            copies[(name, r.get("start"), r["end"])].append((day(r["filed"]), float(r["val"])))
    # Every change between two filed copies of one period's share count, as (factor, last old filing, first new filing).
    changes = []
    for values in copies.values():
        values.sort()
        for (old_filed, old), (new_filed, new) in zip(values, values[1:]):
            if new_filed > old_filed and old > 0 and new > 0:
                changes.append((new / old, old_filed, new_filed))
    # One event per ratio whose tagged dates are close together.
    events = []
    for ratio, end, filed in sorted(tagged):
        last = events[-1] if events else None
        if last and last["ratio"] == ratio and (end - last["last"]).days <= SAME_EVENT_DAYS:
            last["last"], last["facts"] = end, last["facts"] + 1
        else:
            events.append({"ratio": ratio, "first": end, "last": end, "facts": 1})
    for event in events:
        ratio = event["ratio"]
        spanning = [c for c in changes if c[1] <= event["last"] + dt.timedelta(days=100) and c[2] >= event["first"]
                    and c[2] <= event["last"] + dt.timedelta(days=800)]
        direct = [c for c in spanning if near(c[0], ratio)]
        inverse = [c for c in spanning if ratio > 0 and near(c[0], 1 / ratio)]
        if ratio <= 0 or near(ratio, 1, 0.001):
            event["status"] = "not a split ratio"
        elif direct and len(direct) >= len(inverse):
            event["status"] = "confirmed: new per old"
        elif inverse:
            event["status"] = "confirmed: stated old per new"
        elif spanning:
            event["status"] = "contradicted: share counts restated by nothing near it"
        else:
            event["status"] = "uncheckable: no period filed on both sides"
        event["periods"] = len(direct or inverse)
    # Clean-factor restatements that no tagged ratio explains.
    jumps = []
    for factor, old_filed, new_filed in sorted(changes, key=lambda c: c[2]):
        clean = next((c for c in CLEAN if near(factor, c, 0.01)), None)
        if clean is None:
            continue
        for jump in jumps:
            if jump["factor"] == clean and old_filed <= jump["new"] and new_filed >= jump["old"]:
                jump["old"], jump["new"], jump["periods"] = max(jump["old"], old_filed), min(jump["new"], new_filed), jump["periods"] + 1
                break
        else:
            jumps.append({"factor": clean, "old": old_filed, "new": new_filed, "periods": 1})
    jumps = [j for j in jumps if j["periods"] >= 3]
    for jump in jumps:
        jump["tagged"] = any(
            (near(jump["factor"], e["ratio"]) or (e["ratio"] and near(jump["factor"], 1 / e["ratio"])))
            and jump["old"] - dt.timedelta(days=400) <= e["last"] and e["first"] <= jump["new"] + dt.timedelta(days=100)
            for e in events)
    return os.path.basename(path), bool(copies), events, jumps


def main():
    root, out = sys.argv[1], sys.argv[2]
    files = {}
    for path in glob.glob(f"{root}/daily-*/**/*.json", recursive=True):
        name = os.path.basename(path)
        if name[:-5].isdigit():
            files[name] = path
    with multiprocessing.Pool() as pool:
        found = pool.map(company, sorted(files.values()), chunksize=8)
    events = [e for _, _, es, _ in found for e in es]
    jumps = [(n, j) for n, _, _, js in found for j in js]
    print("companies", len(found), "with share counts", sum(has for _, has, _, _ in found),
          "with a tagged ratio", sum(bool(es) for _, _, es, _ in found))
    print("tagged events", len(events))
    for shape, keep in (("ratio above 1", lambda r: r > 1.001), ("ratio below 1", lambda r: 0 < r < 0.999),
                        ("ratio 1 or not positive", lambda r: not (r > 1.001 or 0 < r < 0.999))):
        counts = collections.Counter(e["status"] for e in events if keep(e["ratio"]))
        print(f"  {shape}:", dict(counts.most_common()))
    print("restatements by a clean factor in 3 or more periods:", len(jumps), "in", len({n for n, _ in jumps}), "companies")
    print("  explained by a tagged ratio:", sum(j["tagged"] for _, j in jumps), "| not tagged:", sum(not j["tagged"] for _, j in jumps))
    print("  not tagged, by direction:", dict(collections.Counter("forward" if j["factor"] > 1 else "reverse" for _, j in jumps if not j["tagged"])))
    ratios = [e["ratio"] for e in events if e["status"].startswith("confirmed")]
    if ratios:
        places = max(len(f"{r:.10f}".rstrip("0").split(".")[1]) for r in ratios)
        print("confirmed ratios: min", min(ratios), "max", max(ratios), "decimal places", places)
    with open(out, "w") as handle:
        json.dump([{"file": n, "events": es, "jumps": js} for n, _, es, js in found if es or js], handle, default=str)


if __name__ == "__main__":
    main()
