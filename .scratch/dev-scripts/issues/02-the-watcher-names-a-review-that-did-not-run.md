# The merge watcher names a review that did not run

Status: resolved

The operator asked to "review pr 2928 check all reviews" (2026-12-21). #2928 had no review: its one Tessl comment says Tessl
did not review it because the organization's credits ran out, and so do #2909 to #2932, 24 pull requests. The watcher
printed "Tessl findings: 0" for each.

Five whys: the report said 0 findings → the watcher counts Tessl's line comments only → a run that reviews nothing writes
no line comment, only a notice on the PR → the watcher never read the PR's own comments → it was written for a reviewer
that always reviews. Fix: it reads Tessl's latest notice and names a run that did not review.

## Parts

- [x] The watcher prints Tessl's notice ("Tessl did not review this pull request: <why>") and no "0 findings" beside it; findings still print beside a later notice (tests/contracts/test_merge_on_green_reads_tessl.py::test_a_tessl_run_that_reviewed_nothing_is_named_never_counted_as_no_findings, failed first with `'Tessl findings: 0' == 'Tessl did no...'`; ::test_findings_are_still_printed_beside_a_later_notice; run on #2928 it prints the credits notice) (2026-12-21 20:07 ET)
- [x] #2928 weighed: it changed two lines of ticket 16 only; the code that ticket records was reviewed on the three axes in #2925 and #2927, whose fixes the ticket names (2026-12-21 20:07 ET)
- [ ] ~~Tessl's credits renewed~~ deferred to the operator: buying credits is theirs; until then every PR has the three-axis review only
- [x] Learning → skill: CLAUDE.md "Merging", a PR Tessl did not review is reported as having had no outside review (2026-12-21 20:07 ET)
