# The captures run on a schedule, and the Mac holds only the schedule

Type: task
Status: open
Blocked by:

## Question

Nothing starts a capture today: each source goes stale until someone runs the script by hand. The operator ruled
(zero-cost Mac schedule): the Mac holds the schedule and nothing else. Nothing is downloaded to the Mac; every capture
writes straight to the bronze bucket, and everything else is configuration.

## Ruling

No schedule is switched on (operator, 2026-12-22: "can I switch it on? It no just run it once"). The due days were captured by one run,
to the captures folder on the Mac. Nothing below is built, and a further provider run needs the operator's word.

## Checklist

- [x] The one run, 2026-12-22 08:43 to 09:23 ET, at most 7 requests a second: 11,077 files, none missing, none refused, each source exit 0: 13F tables 1, company facts 20 and company submissions 2,668 for 2026-12-21; insider filings 8,388 for the 11 business days from 2026-12-07 to 2026-12-21. Not loaded: a load was not asked for (2026-12-22 09:27 ET)

- [x] Rule in the skill: data-onboarding LOAD.md "The Mac runs only the schedule"; pointer in data-operations INSTALL-SOURCE (2026-12-02 16:00 ET)
- [ ] ~~List the captures to schedule and their cadence from the capture files (daily for the index-driven ones, monthly for the listing ones)~~ deferred to the operator's request for a schedule: no schedule is switched on
- [ ] ~~One schedule entry per capture, configured (no new script): it runs the generic capture with `--captures s3://<bucket>/load/captures`~~ deferred to the operator's request for a schedule: no schedule is switched on
- [ ] ~~The Mac needs the provider identity file and the AWS login only; nothing is stored on the Mac and no capture folder is kept~~ deferred to the operator's request for a schedule: no schedule is switched on
- [ ] ~~The Mac asleep or off at the hour: the next run captures the days it missed (a gap is filled by the capture), proved on one missed day~~ deferred to the operator's request for a schedule: no schedule is switched on
- [ ] ~~Provider requests are the capture files' own URLs; a run reports its request count~~ deferred to the operator's request for a schedule: the approval covers the one run
- [ ] ~~Learning → skill: schedule wording in data-operations once the first scheduled run is proved~~ deferred to the operator's request for a schedule: no schedule is switched on

## Independence

Cut a fresh branch and worktree off `origin/main`. Hosted loads read the captures a schedule writes; the load itself is not
scheduled by this ticket.
