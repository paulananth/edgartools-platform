# A hosted run keeps its documents where the Mac can read them

Type: task
Status: resolved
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

- [x] Where the documents go (operator chose option A, 2026-12-03 08:17 ET): the task keeps its addresses (`file:///data/manifests`); the keeper puts the folder in the bronze bucket's `load/manifests` when the task ends (task role: `PutObject` there); the Mac's reader maps those addresses to the bucket (`BOOKKEEPING_ARTIFACT_MAP`, set by `aws-catalog.sh`). Tests: `test_a_document_addressed_on_the_task_disk_is_read_from_the_prefix_the_task_kept_it_under` (failed before: `Artifact missing or unreadable`), `test_the_run_documents_are_kept_in_the_bucket_under_their_own_paths` (failed before: no `keep_documents`)
- [x] Finding (2026-12-03 12:43 ET), `aws-2026-12-03-ownership-7`: the keeper uploaded the task disk (150 objects, 9.4 MB) and the Mac's reader maps the addresses (it reads the S3 object for an address it holds), but the quality read still stops: "Artifact missing or unreadable" for a run's receipt under `load/<source>/<target>/<run time>/bundle-N/manifest/`. A bundle folder is removed from the disk the moment its run is verified complete (`rules/loading.py` `bundle()`: "Bookkeeping keeps the manifest's hash, the capture keeps the bytes, so the prepared files go"), and the receipts the quality evidence reads sit in that folder; only the folders of runs that stopped are left, and those are what the bucket holds. A choice for the operator: keep the receipts when the bundle folder is removed (smallest), or write the quality result to the catalog when the run completes, before the removal
- [x] The unit outputs, the receipts among them, stay when a verified bundle's folder is cleaned; only the document list and the prepared inputs and records go (2026-12-03 13:06 ET; `rules/loading.py` `keep_receipts`; `test_each_new_bundle_is_prepared_submitted_and_driven` failed first: the folder held no file; the smallest fix after the operator's option A for this ticket; the Spec review found silver land receipts sit in a folder of their step)
- [x] The catalog commands receive the address map (2026-12-03 14:34 ET): the forced silver run `aws-2026-12-03-ownership-silver-force` (14:07 to 14:32 ET) still read "not published" through `aws-catalog.sh` although the same read succeeded in-process (the quality aggregate for the run returned): `status_env` passes only a short allowlist, which dropped `BOOKKEEPING_ARTIFACT_MAP`. `test_the_status_command_gets_the_address_map_of_a_run_whose_documents_are_kept_elsewhere` failed first
- [ ] ~~A hosted run's quality results published and read back~~ deferred to ticket 40 (the operator gave the opt-in for good): after the fixes, the Mac reads a hosted run's documents and returns its quality summary without a read error (forced runs `aws-2026-12-03-ownership-silver-force`, `aws-2026-12-03-ownership-mastering-force` and `aws-2026-12-04-adv-silver-force`; each summary: "No step requested a supported quality receipt"). No step asks for one: quality evidence is opt-in per frozen step (`silver.quality.evidence.v2`, `mdm.quality.evidence.v1`) and stays off until the operator records the recovery evidence and authorizes it (`skills/bookkeeping/RECOVERY.md`). A published quality result needs that decision first (2026-12-03 20:19 ET)
- [x] Terraform applied and the image deployed from `main` (revision 32 and later); the run documents of every hosted run since are in the bucket after its task ends, and the Mac reads them (2026-12-03 20:19 ET)
- [x] Learning → skill: HOSTED-LOADS.md "The catalog and Grafana are on the Mac" names where a run's documents are (2026-12-03 08:13 ET)
