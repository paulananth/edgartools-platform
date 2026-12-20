# 04. The reviewer's findings on the semantic views

Status: open

The advisory reviewer's five valid findings on PR #2875, and five on files that PR removed or rewrote.

- [x] A join is tried on the leading columns of the parent's key only, so two tables' line numbers never match by chance (2026-12-20 14:12 ET):
      `test_line_numbers_that_match_by_chance_are_no_join` failed first (`assert 'row' is None`)
- [x] A metric held under another term is sent again (2026-12-20 14:12 ET): `test_a_metric_held_under_another_term_is_sent_again`
- [x] A backup is owner-only from its creation, and a failed one never deletes another's (2026-12-20 14:12 ET):
      `test_a_backup_is_private_while_it_is_written_and_leaves_anothers_alone`
- [x] A worked query names the master a merged one became (2026-12-20 14:12 ET): on the hosted store (read as the catalog reader) no identifier is held by a merged master, so no figure changes
- [x] Not applied (2026-12-20 14:12 ET): the findings on `semantic.py`, on deploying a Snowflake semantic view and on `gold.finance.yaml`; the merged PR holds none of that text
- [x] The corrected queries are written live and read back (2026-12-20 14:12 ET): `semantic_views.py apply`, 7 queries sent, then 0 missing, 51 joins borne out
- [x] Review (2026-12-20 14:12 ET): `risky-reviewer` on three axes, nothing blocks; GoF: leave it. The one unproved assumption (the column that ties a metric to its
      term) is proved by the live `check`
- [ ] Tessl on the merged PR (Major): the finance view resolves advisers after removing duplicates, so a fund can be counted twice; check it with a question that counts funds by adviser, and fix the view or answer the thread
- [x] Learning → skill (2026-12-20 14:12 ET): `skills/semantic-views/SKILL.md` (a trailing line number alone never joins)
