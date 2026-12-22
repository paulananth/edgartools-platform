# The merge watcher names a review that did not run

Status: resolved

The operator asked to "review pr 2928 check all reviews" (2026-12-21). #2928 had no review: its one Tessl comment says Tessl
did not review it because the organization's credits ran out, and so do #2909 to #2932, 24 pull requests. The watcher
printed "Tessl findings: 0" for each.

Five whys: the report said 0 findings → the watcher counts Tessl's line comments only → a run that reviews nothing writes
no line comment, only a notice on the PR → the watcher never read the PR's own comments → it was written for a reviewer
that always reviews. Fix: it reads Tessl's own run on the merged head, whose title says whether it reviewed ("needs credits" against "completed an advisory review"), and names a run that did not review.

## Parts

- [x] The watcher prints "Tessl did not review <head>: <Tessl's title and summary>" and no "0 findings" for a run that could not review (tests/contracts/test_merge_on_green_reads_tessl.py; Tessl's run on #2932's head reads "Tessl Reviewer needs credits", on #2900's "completed an advisory review") (2026-12-21 20:07 ET)
- [x] #2928 weighed: it changed two lines of ticket 16 only; the code that ticket records was reviewed on the three axes in #2925 and #2927, whose fixes the ticket names (2026-12-21 20:07 ET)
- [x] Spec review: a notice comment can be stale or hidden by a later comment, and a merge that did not wait for Tessl printed "0 findings"; the watcher reads Tessl's run on the merged head instead of its comments, and says "not read" after a merge that did not wait (::test_a_tessl_run_that_could_not_review_is_named_never_counted_as_no_findings and ::test_a_tessl_still_running_after_the_wait_does_not_hold_the_merge, both failed first on the watcher of main) (2026-12-21 20:10 ET)
- [ ] ~~Tessl's credits renewed~~ deferred to the operator: buying credits is theirs; until then every PR has the three-axis review only
- [x] Learning → skill: CLAUDE.md "Merging", a PR Tessl did not review is reported as having had no outside review (2026-12-21 20:07 ET)
