# A check worth running

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

A check is a bet that one named defect is plausible and that someone will act on it. Every check costs a run on every
load, a line in the catalog and a failure count a steward must read, and a check that never fails gives false assurance. A
column-by-column sweep of generic tests fails all three. Think before writing: which decision breaks, how it could break,
what shows that it does, and who acts.

There is no fixed list of checks that matter. The six quality dimensions (completeness, validity, uniqueness, timeliness,
consistency, accuracy) sort checks and say nothing of which are worth running. The catalogs (TestGen's test types, the Open
Data Contract Standard's library metrics, a catalog's built-in tests) are menus. Cost of a defect picks from the menu, so a
source gets as many checks as it has costly, plausible defects: usually a handful, never one per column.

## 1. The gate: five answers before a check is written

Write the answers in the rule's `why`, in plain words. A check with an unanswered question is not written.

1. **What breaks if it is false?** Name the output, the decision or the join that reads wrong. "Completeness" is a dimension,
   not a consequence.
2. **Does something already enforce it?** The silver table refuses an empty or repeated key and a wrong type; the reader
   applies a declared identifier shape; a link declares its inclusion. A check that restates these is refused.
3. **What shows it can fail?** The profile's count of failing rows, a recorded incident, or the provider's own documented
   behaviour, named. A rule the clean data passes at 0 stays only when the defect has happened or the source documents it.
4. **Who acts, and how?** The failure action (`flag`, `withhold`, `exception`) and the steward who reads it. A statistic
   nobody acts on is a metric to report, not a check to run.
5. **Which planted defect fails it?** `measure` plants one failing record per check. A check no plausible defect can fail
   is deleted.

## 2. Not worth writing

- A restated schema constraint: not-empty on a never-empty column, a unique key, a type, a length.
- A tautology of the load: a value the rule has just derived exists; a column the reader fills from a constant is that
  constant.
- A rule another rule already covers: the same columns and the same condition, or a closed list copied from a code table
  that a reference check already carries (use the reference).
- A format check on an identifier the reader already validates with its registered shape and check digit.
- A statistic without a baseline or an owner: a mean within a range chosen from one delivery.
- A count the load's own receipts already show, such as "rows landed is above 0".

## 3. Worth writing, in the order a defect costs

1. **Business invariants across fields.** A date that must not follow another (`not_after`); parts that sum to their
   total; a status that makes another field required (`reason_if_empty`); one value across the rows of a group (`one_value`);
   a figure in the scale of the periods beside it (`out_of_scale`: judge each side apart, and an end of the series only where a
   start-up's small first years are not the finding);
   a parent and its children that must agree.
2. **Relationships.** A link resolving at its declared inclusion; one master for an identifier; a child row with no parent;
   two sources stating one fact two ways.
3. **Change between deliveries.** A swing in volume against the last delivery, a jump in a field's empty share, a jump in the
   set-aside share, the age of the newest record. These need the previous delivery's evidence, which the load records
   (`records`, `empty_rate`, `newest_age_days`).
4. **Identity and standards.** A registered identifier with its check digit; a code in its published code set; a stand-in
   (none, all zeros) in a field that must carry meaning.
5. **Reconciliation with an authority.** A count or total against the provider's own published figure. Accuracy is claimed
   only against a declared authoritative reference.

Tier 1 and 2 checks are the ones a profile cannot suggest from a column alone: read the part's definition, its keys and its
links, and ask what a steward would be embarrassed by. [Choose checks from a profile](GENERATE.md) then supplies the
column-level candidates, each of which still passes the gate.

## 4. Think first, per part

1. List who reads the part and what each reader does with it.
2. For each reader, write the three most costly ways the part could be wrong, in plain words.
3. Find evidence for each in the profile or the source's own documentation, and drop the ones with none.
4. Pick the cheapest engine check that catches each; a defect no test type carries is a new test type, ticketed.
5. Plant a defect, see the check fail, and write the failure action with the steward's reason.

## 5. Count on real rows before writing

Run each candidate over a real loaded delivery and read how many rows it flags, with the failing values' shapes, never the
values. Count with the writer's own checks, over every row: a profiler's zero is its own test of a shape, not this check's
verdict, and a comment that states a count states the one that run gave. A count a steward cannot read (thousands of rows, mostly one stand-in such as "N/A") means the stand-in is nulled in
the reader first, then the check is counted again; a naive "parts sum to a total" counts every all-zero row as a breach, so
state the allowance, and read the failing sums too: filers round, so the sums that miss by a hair (100.00000001) are
not breaches, and the `tolerance` of a `parts_sum` is chosen from the counted misses. A silver spec's `dq_checks:` may change on a table a store holds: register the spec again (`silver register`) before
the next load. Files already processed are skipped by a normal load, since a checks change is not part of their processing
identity: load them with `--force`. A DQ check adds no column to the table; its results are counts in the load's receipt.
