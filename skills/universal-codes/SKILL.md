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

3. Identify the standard's maintainer and record its release and publication rights in the ark's
   [provider registry](../data-operations/PROVIDERS.md). Use retained evidence first. If a provider request is needed,
   follow [Data Platform's hard stops](../data-platform/SKILL.md#hard-stops): permission is per request.
   A refusal stops that request; an alternate authority page needs its own permission.
4. Apply RDM eligibility (`docs/specs/rdm/spec.md`, §1.1). A delivery's values are not the authority's list.
   Access does not establish redistribution rights. If public redistribution is restricted or unverified,
   stop the RDM draft; [Data Modeling](../data-modeling/SKILL.md) decides whether and where the part may land.

## Measure the file, then build

5. Measure entries, distinct codes, entries missing a code and code shapes; compare with overlapping held sets.
   Record discrepancies. Carry the authority's labels, hierarchy, status, crosswalks and release date into the draft.
6. Use [CODE-SETS](../data-profiling/CODE-SETS.md) for draft, version diff, recorded operator approval and publication.
   Only a published `pin.json` whose digest matches the canonical bytes is ready for consumer configuration.
   If rebuilding the set requires a code change, including a reload-script change, follow the
   [configuration-only boundary](../data-onboarding/SKILL.md#hard-stops): file the engineering ticket and stop there.

## How a rule reads it

7. A **check** reads a set with `in_reference@1`, which names the set and its pinned sha256 (a country, a currency).
8. A **fix** that needs a table (a telephone number that needs its country calling code) reads the pinned set through the same
   pin: its args `table` and `sha256`, as a check's. A fix that cannot read the value from the set leaves it as filed and a
   check counts it.
9. A silver column names its set in `code_set`, so the catalog shows "a code of `<set>`".
10. Name the set in `reference-pins` before a rule reads it. Adding a pin is configuration, not
    [activation approval](../data-platform/SKILL.md#hard-stops).

## Telephone numbers

A telephone number is written in ITU-T E.164: a plus sign, a country calling code of one to three digits and the number, at most
fifteen digits in all. The country calling codes are the standard's own list, assigned by the ITU; a code is shared by
several countries in a numbering plan (the North American plan uses `1`), so a calling code does not name one country. A rule that
rewrites a number reads the calling code of the number's own country from the held set; a number whose country is not known is
left as filed. The list holds no national numbering plan, so a national number that has a trunk prefix and no calling code is not
rewritten.
