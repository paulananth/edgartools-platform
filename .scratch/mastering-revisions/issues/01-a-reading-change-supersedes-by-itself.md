# A deliberate reading change supersedes by itself, and superseded versions of snapshot sources do not pile up

Status: open
Priority: P2
Type: feature

Operator, 2026-12-07: "Is storing of revisions over engineering, run 7 wastes analysis", then "Yes" to writing the two recommendations as one ticket.
The verdict of the analysis: keep the revision (it orders a source record's versions and makes a reload safe); the waste is in how it is
managed. Evidence is from the OpenFIGI and N-PORT reload of 2026-12-07 (ticket `gold-readiness/16`), counts on the hosted stores, read-only.

## The seven wastes, measured

| Waste | Measured | Verdict |
|---|---|---|
| Transport | one bigint in each stage record, nothing copied | none |
| Inventory | superseded versions stay: OpenFIGI holds 771,219 records at revision 0 beside 771,219 at 3, 282 at 1 beside 282 at 4, 318 at 2 beside 318 at 5 | waste for a snapshot source nothing replays |
| Motion | a person reads the stored revisions, picks a higher number, edits `sources/<source>/inputs.yaml`, opens a PR: twice on 2026-12-07 (#2483, #2484); `sec.ownership` carries the same hand-raised floor | waste |
| Waiting | `nport-security` refused after 15 minutes (13:34 to 13:49 ET); the fix then needed a merge, an image build and an ECR publish | waste |
| Over-processing | the refusal comes when a record is written, after the chain has prepared the whole delivery | waste |
| Over-production | an ordering number is cheap and the Stage needs it | none |
| Defects | the refusal catches a rule or file changing content behind our back, which is wanted; but a deliberate reading change looks the same as an accident | mixed |

## Root cause (five whys)

The Stage compares a record's content at its revision with what it holds, and the revision is the delivery's date or a number a person wrote
down. A changed reading changes content, so the Stage cannot tell "we changed the reading on purpose" from "something changed behind our
back", and the only way to say "on purpose" is to raise the number by hand, after the refusal.

## What must stay true

- A record at one revision, read under one processing identity, with other content is still refused (the guard on real accidents stays).
- Replay of the same inputs under the same identity gives the same result.
- Evidence is not deleted for a source whose history is read.

## Parts

- [ ] **Read reality first.** Where the revision comes from today (the delivery date's ordinal, a `revision:` floor in `inputs.yaml`, a daily folder's own), where the refusal is raised, and what a processing identity is (the source's rules and shared inputs, as the Change Journal keys it). State each with the code and a real count.
- [ ] **Decide the rule, with the operator.** Options to weigh: (a) the processing identity is stored on the record's provenance, and the refusal compares content only within one identity, so a new identity at the same revision supersedes (no hand-raised number); (b) the revision becomes the delivery date plus a sequence that rises when a delivery's identity changes (needs a registry of past identities per delivery); (c) keep it as is and only add the readiness check. Recommendation: (a), the smallest change that keeps the guard; say what it costs (a field on every stage record) and how records stored before it (no identity) rank.
- [ ] **Tests first, on real PG16 with invented records through the Merge Stage:** the same revision under a new identity supersedes and the old content stops holding; the same identity with other content is refused; the latest identity wins whatever the order of arrival; the same input twice changes nothing. Each fails before the change, named with its assertion.
- [ ] **Retire the hand-raised floors** (`sources/openfigi/inputs.yaml` 3, 4, 5; `sources/sec.nport.security/inputs.yaml` 739798; `sources/sec.ownership/inputs.yaml`) once the rule makes them unnecessary, and say what a future reload now needs (nothing).
- [ ] **Retention of superseded versions.** Count each source's superseded stage records and who reads them (replay, a history question, Gold, the mirror, any report). Decide per source kind (a snapshot such as OpenFIGI or GLEIF, a restating source such as filings) how many versions stay, write the rule where the Stage's retention is configured, with a test that a pruned version no longer holds an identifier and that the current one is untouched, and report the rows saved.
- [x] **Related, not parts here:** the plan-time advice that names a held revision before a run, and the write-nothing dry run, are ticket `mastering-revisions/02`. Force publish already gives an automatic revision (the load's time and the delivery's place); this ticket's question is whether a changed reading should need it. (2026-12-07 15:17 ET)
- [ ] Learning → skill: `skills/data-operations/SKILL.md` ("A reload whose inputs changed needs `--revision N`") and `skills/mdm-engineering`, or none.
