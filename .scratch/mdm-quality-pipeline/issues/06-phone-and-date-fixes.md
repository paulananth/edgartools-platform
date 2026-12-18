# Two MDM fixes: a phone in international format, a creation date held to its registration date

Type: task
Status: resolved
Priority: P2
Blocked by: none
Labels: wayfinder:task
Map: [MDM quality pipeline](../map.md)
Skill: [Data Quality](../../../skills/data-quality/SKILL.md)

## Question

Two rulings, given by the operator, need two generic fixes in the MDM quality evaluator.

## Rulings

- Phone (operator, 2026-12-16): "use International documented format": a phone is written in ITU-T E.164, a plus sign, the country code and the number, digits only.
- Dates (operator, 2026-12-16): "use registration date": when the LEI record's entity creation date is later than its initial registration date, the creation date takes the registration date. The source's value stays on the record as the original.

## Evidence (a tenth of the hosted Company masters, 295,414)

- 2,564 phones in four written forms; 2,226 hold ten digits, 338 hold other counts.
- 1,179 of 244,311 creation dates are later than their registration dates (56 by one day, median 750 days).

## Checklist

- [x] Consult the GoF reviewer: the FIXES table is the seam, two entries and no new structure (verdict: leave the structure; 2026-12-16 07:59 ET)
- [x] `phone_international@1` and `cap_date_at@1` in `bezalel/mdm/quality.py`, with tests that fail on the old code (an unknown fix name: KeyError) (2026-12-16 07:59 ET)
- [x] sec.company quality: `phone_to_international_format` fix and a check that counts a phone the fix could not write in the format (2026-12-16 07:59 ET)
- [x] gleif.level1 quality: `creation_date_not_after_registration_date` fix (2026-12-16 07:59 ET)
- [x] Measure both fixes with the evaluator's own code on the hosted sample, count what each changes and what is left: 2,211 of 2,564 phones rewritten, 353 left; 1,179 of 244,311 dates capped (2026-12-16 07:59 ET)
- [x] Regenerate the workbooks, re-record answers, run the guards (2026-12-16 07:59 ET)
- [x] Country calling codes: `itu-e164-calling-codes` version 1 (217 codes, 204 with a country, 4 shared, 13 without one) drafted from ITU Operational Bulletin 1114's annex, approved under operator, 2026-12-16: "Approved don't ask permission for reference data load", published and pinned (sha256 equals the pin) in `reload_rdm.py` and `reference-pins.finance.yaml` (2026-12-16 08:18 ET)
- [x] `phone_international@1` reads the pinned set (args `table`, `sha256`): a number that begins with its country's own calling code takes the plus, ten digits of a country with code 1 take it; measured on the hosted sample: 2,440 of 2,564 rewritten (229 more than before), 124 left as filed (trunk-prefix national numbers, extensions); `sec-company-quality-v3`, workbook regenerated, answers re-recorded (2026-12-16 08:18 ET)
- [x] Publish the catalog and read it back from main after #2748: confirmed, 106 quality cases (103 before), 150 tables, 327 pipelines, 293 lineage edges, 0 per-load results (2026-12-16 08:36 ET)
- [x] Learning → skill: data-quality MDM-CHECKS, section "A fix that rewrites a value" (2026-12-16 07:59 ET)

## Answer

Both fixes landed. The catalog was published and read back from main after #2748: 106 quality cases, 150 tables, 327 pipelines, 293 lineage edges, 0 per-load results. `data-quality` MDM-CHECKS, "A fix that rewrites a value", states the rule.
