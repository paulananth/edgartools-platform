# A hosted run keeps its documents where the Mac can read them

Type: task
Status: open
Blocked by:

## Question

A hosted load's frozen rules and input manifests are written under `BOOKKEEPING_MANIFEST_ROOT`, which the load task sets to
`file:///data/manifests` on the task's own disk. When the task ends the documents are gone from reach: `rules catalog publish
--bookkeeping-run` and `rules catalog status` run on the Mac read Bookkeeping, find the document's address, and stop with
"Artifact missing or unreadable". So no hosted run's quality result reaches the catalog (ticket 30's finding).

The artifact reader already accepts `s3://` as well as `file://`. Decide and set the manifest root of a hosted run to an object
store location the Mac can read (the task's role needs write access and the Mac's login read access), then publish one hosted run's
quality results. `rules/driving.py` `manifest_root` accepts only a local folder: the Mac-side load driver keeps that, and the
hosted tasks use the object store. A deploy and code change: ask first.

## Checklist

- [ ] Where the documents go (bucket and prefix), the task role's write grant and the Mac's read grant
- [ ] A hosted run's quality results published and read back
- [ ] Learning → skill: HOSTED-LOADS.md "The catalog and Grafana are on the Mac" loses its "not published" caveat, or "none"
