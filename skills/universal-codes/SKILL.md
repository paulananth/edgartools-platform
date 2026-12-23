---
name: universal-codes
description: Find or bring an authority-maintained code list into RDM as one published code set with a version pin. Use when a rule, fix or check needs a standard, or when someone asks whether the platform holds it.
---

# Universal codes and standards

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

Universal Codes owns identifying the authority's list and resolving it to one RDM code set. Start with the standard
a rule needs, what RDM already holds and any retained authority evidence. Return a usable published set, version
and pin, or the evidence needed to propose a new set or version through [CODE-SETS](../data-profiling/CODE-SETS.md).
Neither a found list nor a draft is a pin or permission to publish.

[Data Modeling](../data-modeling/SKILL.md) owns the source part's class and which field uses the set;
values observed in a delivery are not the authority's list. [Data Quality](../data-quality/SKILL.md) owns
what the consuming check or fix does. [Data Onboarding](../data-onboarding/SKILL.md) or
[Refining Rules](../refining-rules/SKILL.md) owns wiring the published pin into a new or live feed, respectively.

## Is it held?

1. Use `bezalel rdm list` and `bezalel rdm describe <code set>` to compare what the standard means, not just its name.
2. Reuse a held set and its pin when they cover the requirement, including a request under an alias. A changed authority
   release goes through a new version of that set, never a second set.

## Which authority

3. Name the **authority** of the list: the body that maintains it (a maintenance agency, a union, a statistics division), not a
   site that copies it. A list copied from a data delivery is not a universal code (the RDM spec, `docs/specs/rdm/spec.md`: no value
   from a data delivery). The authority and the provider's terms are one row under
   "Reference sets of our own" in the ark's rows of the [provider registry](../data-operations/PROVIDERS.md).
4. **The file comes from the authority, with the operator's permission for each request** (`CLAUDE.md`, "Commits, PRs and
   secrets"). Look on the machine first; ask for one named request when nothing is there; record the permission in the
   operator's words and the request that was made. A page that refuses a script (a bot challenge) is not retried: say so and
   ask which other authority page to use.
5. A standard that a licence closes (its list is not free to publish to a public repository) is not drafted
   ([CODE-SETS](../data-profiling/CODE-SETS.md), the first note): land it in silver as a personal column.

## Measure the file, then build

6. Measure the file before a set is drafted: how many entries, how many distinct codes, how many entries without a code, and what
   the codes look like (their shapes). Compare with a set already held that overlaps it (a country list against a currency
   list). A count that does not match is a finding, not a rounding.
7. Build the draft by [CODE-SETS](../data-profiling/CODE-SETS.md): one code each, its label in the authority's words, a
   reference hierarchy only where the authority gives one, `status: invalid` for a code the authority marks withdrawn or
   reserved, a crosswalk to a held set where the authority names one, and the authority and the date of the file in the set's
   `authority`. Publish it to the repository (`rules/reference/published/<set>/<version>/`) and check its sha256 against the pin.
8. Add the set to `scripts/dev/reload_rdm.py` (its words and its place in `ORDER`) and a row to the ark's provider rows.

## How a rule reads it

9. A **check** reads a set with `in_reference@1`, which names the set and its pinned sha256 (a country, a currency).
10. A **fix** that needs a table (a telephone number that needs its country calling code) reads the pinned set through the same
    pin: its args `table` and `sha256`, as a check's. A fix that cannot read the value from the set leaves it as filed and a
    check counts it.
11. A silver column names its set in `code_set`, so the catalog shows "a code of `<set>`".
12. Name the set in `reference-pins` before a rule reads it: a pin no rule names is no part of what a source's files are
    recorded under.

## Telephone numbers

A telephone number is written in ITU-T E.164: a plus sign, a country calling code of one to three digits and the number, at most
fifteen digits in all. The country calling codes are the standard's own list, assigned by the ITU; a code is shared by
several countries in a numbering plan (the North American plan uses `1`), so a calling code does not name one country. A rule that
rewrites a number reads the calling code of the number's own country from the held set; a number whose country is not known is
left as filed. The list holds no national numbering plan, so a national number that has a trunk prefix and no calling code is not
rewritten.
