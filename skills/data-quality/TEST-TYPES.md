# Make a test type from a defect

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

A test type is the way one DQ check judges its rows (`CONTEXT.md`, **Test Type**; the word is DataKitchen TestGen's own).
A silver spec names it in the check's `check:` key. The engine's list is `TEST_TYPES` in
`bezalel/silver_writer/checks.py`: one entry for each type, holding the keys it takes, what refuses it on a spec, and the
rows it fails. Say "test type": an entity type is a category of golden record, and "type" alone is also a column, an identifier
and a relationship.

## Decide whether the defect needs one

1. **Start from a defect measured on the delivery**, never from a list of test types ([WORTH](WORTH.md)). Name the
   cheapest test type the engine has that catches it (the list is in [SKILL](SKILL.md#test-types-what-outside-standards-add-datakitchen-testgen)).
   Only a defect none of them carries needs a new one, and it is ticketed.
2. **Look for the outside twin first**: TestGen's test types, in `docs/research/datakitchen-testgen-test-types-2026-11-02.md`
   and `docs/research/datakitchen-testgen-generation-2026-12-14.md`. Take its meaning, not its SQL. A TestGen test that
   compares with an earlier run (drift, trend) has no twin here, because the platform keeps no such baseline.
3. **Refuse a test type that restates a constraint the table already holds** (`CONTEXT.md`, **DQ Check**). The engine
   refuses these at registration (`not_null` on a column that cannot be empty, `unique` on the table's whole key), and
   landing already refuses a record that holds a field the table does not name, so no test type is made for a changed
   column list.
4. **A list the reference store owns stays there.** A relationship type, a code list or an entity type is not copied into a
   spec as an `in_set` list; a closed list that no store owns may be one.

## Build it

1. One entry in `TEST_TYPES`: the keys it takes (`arguments`, and the `optional` ones), `validate` (refuses what cannot run: a column the spec
   does not have, a column of the wrong type, a parameter that is not a whole number or a decimal in text, a pattern that
   does not compile, a case above) and `fails` (the delivery's rows and its date in, the numbers of the rows that fail out). It names
   no column and no table: one generic function.
   **Count what differs apart.** A check that reports one number for several causes hides the one worth acting on:
   the `identifier` test type counts a wrong shape and a wrong check digit apart (`refused_as`), and the words a filer
   writes for "no value" are a `stand_in` check of their own, measured on the delivery before the list is written.
2. A test that gives each test type its invented rows and checks which fail and which pass, one case for each way it
   can be wrong, and one for each refusal. Name the assertion that failed before the change in the PR.
3. **A test type that judges the delivery, not a row, fails every row of it** (`row_count`, `newest`), so the landing
   report's counts stay row counts, and it takes `flag` only: it cannot keep one row out. An empty delivery has no row to
   fail, so it is `may_be_empty`'s to judge. A date it measures against comes in as `today` of `checks.run`, which a
   recomputation passes from its recorded observation time; `fails` never reads the clock itself.
4. Say what an empty value does. An empty value passes every test type except `reason_if_empty` and `not_null`;
   whether a column may be empty is its `nullable`.
5. Write the new test type into the lists that name them: the module docstring of `checks.py`, [SKILL](SKILL.md), the
   table of [GENERATE](GENERATE.md) that maps a profile result to its carrier, and
   `docs/specs/profiling/findings.md`, section 6.
6. Measure its first use on a real delivery with `bezalel.silver_writer.checks.run` before a spec activates it
   ([SKILL](SKILL.md#test-types-what-outside-standards-add-datakitchen-testgen)): a test type with no count measured is
   not yet worth its place.
