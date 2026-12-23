# MDM checks: measure, write and finish

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Read with [SKILL](SKILL.md) when a source's `quality.yaml` changes. The meaning of each check and its `on_fail` is SKILL's table;
this file is how to measure a master field and what a change must carry.

## Measure a field where the defect is

1. **Read the master and the source records.** A master field is the winner of several sources, so a defect on the master is
   found in the record of one source. Count each field on a sample of the master entity type (its fill rate, its distinct values, the
   shapes of its values with letters as `A` and digits as `9`), then count the same field per source code in the records. A check
   is written on the source whose records carry the defect, never on every source that fills the field.
2. **Count the defects a check could carry, one number each:** empty, padded, doubled spaces, markup, a stand-in word, no letter,
   too short, outside its reference list. A field with no defect gets no check; say "none found" with the sample size.
3. **A field a source gives no value on purpose is no defect.** A source whose records state no name (a link record) is read
   apart from one whose records should.
4. **Say the sample.** Give each count with its denominator and what it is a sample of; the figures stay in the PR, never in a
   rules file or a skill.

## A stand-in list is read the way the check reads it

`placeholder@1` removes every character that is not a letter or digit before it looks the word up, so a list holds `NA` for
"N/A" and "n/a". Test each word the delivery uses against the check itself, with a planted record, before trusting a list: a
list that reads right and misses the commonest word is the usual failure.

## What a change carries

A changed `quality.yaml` is a new quality version (the name moves), and so:

- new files are checked under it; files already loaded are, and take new record ids, only in a forced load: say in the PR whether one is needed;
- its mapping workbook is regenerated (`bezalel rules mapdoc write --only <source>`; `mapdoc check` is clean);
- a recorded answer that holds the source's quality digest is re-recorded (`RECORD_ANSWERS=1`) and only that digest changes;
- a check that reads a reference list names it in `reference-pins`, so the pin moves only the sources that name it;
- a test plants one record that fires each new check and one that passes it, and fails on the old rules.

## A fix that rewrites a value

- A fix keeps the filed value as `original` on the record. Measure it with the evaluator's own code over a sample of the
  masters: how many it rewrote, how many it left, and why those could not be written. A fix never guesses what it cannot read
  (a phone with no known country code stays as filed).
- A fix that leaves a share of values undone gets a check beside it that counts the share, so the work left is visible.
- When two fields of one record disagree and the operator names the one to trust, a fix sets the other from it; a check only
  counts. Without that ruling, flag and leave both.
