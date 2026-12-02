# The captures run on a schedule, and the Mac holds only the schedule

Type: task
Status: open
Blocked by:

## Question

Nothing starts a capture today: each source goes stale until someone runs the script by hand. The operator ruled
(zero-cost Mac schedule): the Mac holds the schedule and nothing else. Nothing is downloaded to the Mac; every capture
writes straight to the bronze bucket, and everything else is configuration.

## Checklist

- [x] Rule in the skill: data-onboarding LOAD.md "The Mac runs only the schedule"; pointer in data-operations INSTALL-SOURCE (2026-12-02 16:00 ET)
- [ ] List the captures to schedule and their cadence from the capture files (daily for the index-driven ones, monthly for the listing ones)
- [ ] One schedule entry per capture, configured (no new script): it runs the generic capture with `--captures s3://<bucket>/load/captures`
- [ ] The Mac needs the provider identity file and the AWS login only; nothing is stored on the Mac and no capture folder is kept
- [ ] The Mac asleep or off at the hour: the next run captures the days it missed (a gap is filled by the capture), proved on one missed day
- [ ] Provider requests are the capture files' own URLs (the operator approved a schedule for them); a run reports its request count
- [ ] Learning → skill: schedule wording in data-operations once the first scheduled run is proved

## Independence

Cut a fresh branch and worktree off `origin/main`. Hosted loads read the captures a schedule writes; the load itself is not
scheduled by this ticket.
