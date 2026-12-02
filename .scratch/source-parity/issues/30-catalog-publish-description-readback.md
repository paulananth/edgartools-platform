# `rules catalog publish` stops on a provider-facts description readback

Type: task
Status: open
Blocked by:

## Question

`rules catalog publish` stops after 739 confirmed writes with "Pipeline projection readback failed": the descriptions of the gleif and sec.company pipeline services and pipelines read back different from what was written (the provider facts text). No source added after them is published, so a new source's pipeline stays "not published" and its run status cannot be sent. Find why those descriptions differ on readback (a length or formatting change by the server is the first thing to check) and make the publish write what reads back. Config or text first; a code change asks first.

## Checklist

- [ ] Cause of the differing description named from a readback of one pipeline
- [ ] `rules catalog publish` completes; the `sec.filing` and 13F pipelines read back
- [ ] Learning → skill: data-catalog, or "none"
