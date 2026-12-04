# Periodic data sets and tables of people

Part of the `data-profiling` skill: [SKILL.md](SKILL.md) says when to read this.

## A data set that comes in periods: profile every retained delivery

A source that publishes each month or quarter is profiled across **every retained delivery**, never one. What one delivery
shows is narrower than the set: a column that is whole numbers in one period has cents in the next, and a table with no rows
in a period is left out of that delivery's archive.

- **Measure each column over all deliveries together** (type, nullable, digits and decimal places). A type measured from one
  delivery refuses the next one's rows at the load. Record each delivery's row count per table, and the total.
- **A member a delivery leaves out is recorded, with the deliveries that lack it.** The mapping declares that member optional
  (`read.optional`), so a period with no rows of that table is not an error and never blocks the periods after it.
- **Several deliveries as several inputs collide** when their members share names (the profiler's tables are named by member).
  Profile one input per member name that holds every delivery's rows, its header once, built from the retained captures;
  record the capture hashes and the archive's hash in the findings. This is a scratch archive, not a source file.
- Compare each delivery's profile with the first through `compare`, and carry a type widened by a later delivery into the findings.

## A table of people: report what decides a person master

For every column that holds a named individual, report counts, never a value: the identifier column beside it (if any), its fill
rate, the identifiers that carry two or more spellings of a name, the names that appear under two or more parents, and the
distinct names against the rows. That evidence decides whether the part is a person master (identified by that identifier, with
a relationship to its parent) or silver only, and it goes to [Data Modeling](../data-modeling/SKILL.md) as an entity candidate,
not left for the mapping to find. Every column that holds a named individual, and every phone number, is recorded `personal`
in the findings, since a drafted spec otherwise says `none`.

**An identifier column's stand-ins are counted before its fill rate.** A column that is never blank may hold a word for none
("N/A") or a repeated digit (all zeros) that one value shared by many names gives away: report the values that sit under
the most names, as counts, and set each aside in the mapping. A stand-in left in makes one master of unrelated people.

