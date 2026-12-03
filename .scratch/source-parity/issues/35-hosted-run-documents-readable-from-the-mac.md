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

- [x] Where the documents go: the bronze bucket's `load/manifests`; the task role gets `GetObject`/`PutObject` there and `ListBucket` on the prefix; `aws-publish.sh logins` sets the root and a local work folder; the driver works in the folder (tests: `test_published_logins_put_a_hosted_run_s_documents_in_the_bucket_the_mac_reads`, `test_a_run_documents_object_store_leaves_the_driver_its_own_local_work_folder`, the second failed before the change with "must name a local folder"); applied and image deployed: pending (2026-12-03 08:13 ET)
- [ ] A hosted run's quality results published and read back
- [x] Learning → skill: HOSTED-LOADS.md "The catalog and Grafana are on the Mac" names where a run's documents are (2026-12-03 08:13 ET)
