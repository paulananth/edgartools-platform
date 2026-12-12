# Each source holds its own matching rules and rank

Type: task
Status: resolved
Blocked by: 05

## Question

Each source's matching rules, its `automatic_rules` entries and its rank for each kind it fills move out of `rules/merge/kinds/*.yaml` and `rules/merge/policy.yaml` into `sources/<source>/merge.yaml` (ticket 05). The policy read (`files.py`, the Mastering Policy) assembles them; the rules check refuses two sources with one rank for a kind; `rules/ranking.yaml`, the install's own, may override a rank. The assembled policy must equal today's, rule for rule, so the change is proved by its input; the policy digest changes, so every source reprocesses once.

## Parts

- [x] The readers assemble the policy from the source folders; the assembled policy equals today's rule for rule: equal
  once list order is set aside, the rank order equal, each source's own rule order equal (`files._assemble_sources`,
  `_split_sources`; 17 `merge.yaml` files; every comment kept) (2026-12-12 14:30 ET)
- [x] A tie in rank is refused; an override in `rules/ranking.yaml` wins; a source ranking another folder's dataset is
  refused (`tests/unit/test_source_policy.py`, 4 tests) (2026-12-12 14:30 ET)
- [x] The rules change guard treats a source's `merge.yaml` as a merge change and reads the base sources
  (`tests/unit/test_rules_change_guard.py`) (2026-12-12 14:30 ET)
- [x] Mapping documents and their tests name the source's `merge.yaml`; the ranking script writes ranks (2026-12-12 14:30 ET)
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered: round trip equal and no comment lost (checked by the
  reviewer); per-root export folders in the tests; an export of a dataset this checkout no longer declares, a rule or
  activation the kind cannot place, and a `merge.yaml` with no `source.yaml` beside it each refused by name; a kind
  workbook goes stale with its sources' `merge.yaml`; stale pointers in rules comments and skills fixed; GoF "leave it";
  mastering store tests 46 (PostgreSQL) and 38 + 8 skipped (MySQL), MDM and architecture 1,122 (2026-12-12 14:30 ET)
- [x] A source's `merge.yaml` counts through its policy slice, never its rules version (`changed_files.source_rules`
  leaves it out): measured, no source's rules version changes; it failed first, the new file changing all 17 (2026-12-12 14:41 ET)
- [x] The one-time reprocess stated in the pull request: 9 of 21 datasets' policy slices change, each only because an
  identifier contract's source list now follows the rank (2026-12-12 14:30 ET)
- [ ] ~~A field's own order (`fields.<field>.sources`) moves to the sources~~ deferred to ticket 18: no kind uses one today; the finance pack's kind files must name no source
- [ ] ~~mdm-engineering REFINING-RULES (two lines: the rank and where a source's rules are)~~ deferred until Codex's
  open change to that file merges (overlap guard)
- [x] Learning → skill: data-onboarding MAP, LOAD and REFERENCE, security-master,
  data-modeling and data-profiling SOURCE-RANKING say a source's rank and rules live in its `merge.yaml` (2026-12-12 14:30 ET)
