# `rules catalog publish` stops on a provider-facts description readback

Type: task
Status: resolved
Blocked by:

## Question

`rules catalog publish` stops after 739 confirmed writes with "Pipeline projection readback failed": the descriptions of the gleif and sec.company pipeline services and pipelines read back different from what was written (the provider facts text). No source added after them is published, so a new source's pipeline stays "not published" and its run status cannot be sent. Find why those descriptions differ on readback (a length or formatting change by the server is the first thing to check) and make the publish write what reads back. Config or text first; a code change asks first.

## Checklist

- [x] Cause: the provider facts text held `daily-<yyyymmdd>` and `daily-<yyyymmdd-hhmm>`; the catalog server drops `<word>` as a tag, so the description read back 7 characters shorter (2026-12-02 10:22 ET)
- [x] `rules catalog publish` CONFIRMED (127 pipelines in 22 services, 207 lineage edges); run status for `sec.filing` and 13F filings confirmed as Successful (2026-12-02 10:22 ET)
- [x] Learning → skill: PROVIDERS.md says an entry holds no `<word>`; a test refuses such text in any catalog description (2026-12-02 10:22 ET)
- [x] Cause of "not published: evidence incomplete or invalid": a hosted run's control documents are stored at `file:///data/manifests/...` on the AWS task's own disk, so `rules catalog publish --bookkeeping-run` run on the Mac stops at "Artifact missing or unreadable" (read from the hosted Bookkeeping store: 6 of 6 recent complete runs of one source fail the same way) (2026-12-03 06:36 ET)
- [ ] ~~Hosted runs keep their run documents where the Mac can read them~~ deferred to ticket 35: a deploy change (a manifest root outside the task's disk)
