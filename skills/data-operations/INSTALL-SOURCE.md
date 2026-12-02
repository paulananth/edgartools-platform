# Install and enable one source

Part of the `data-operations` skill: [SKILL.md](SKILL.md) says when to read this.

## Install and enable one source

Use this when the task is to load and master one Rules source before the next.
The order and the run target come from `rules/source-sequence.yaml`. `after`
is preferred order only. `requires` is a real input dependency. One invocation
submits one source.

1. **Check the wiring.** Select that source alone:
   ```bash
   edgar-warehouse rules sequence check --source <name>
   ```
   Exit 0 and status `configured` means its `target` is a declared Bookkeeping
   target whose steps have workers. Exit 3 with `source_target_not_configured`
   means stop only when that source's `source.yaml` declares no Bookkeeping
   target. The inventory holds one `target`. A source that declares several,
   and whose sequence comment names them in order, is wired: run those
   targets in that order; `rules/source-sequence.yaml` gives the order of
   sources, and a domain skill gives a domain's. Do not add a second inventory
   field, and do not submit another source in its place. A successful check does
   not start a run. Detail is in
   `docs/specs/source-sequencing.md` in the repository.
2. **Check it.** `edgar-warehouse rules check --source <name>`. The files under `rules/` are the rules: nothing
   is saved, approved or activated first.
3. **Register it** (the load does this itself; run it alone only to see the result):
   ```bash
   edgar-warehouse rules register --source <name>
   ```
   It registers the merge rules and the source's Dataset Contracts in the config database's `rules` schema,
   where the merge reads them (the governance file's `CONFIG_URL`, [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment)).
   A source that lands silver, or masters records, needs the silver tables created first
   (data-platform or data-onboarding; `infra/scripts/deploy-silver.sh <name>`): a load creates no table and stops before it submits anything when one
   it writes is missing, or when an env file has no silver login.
4. **Load it.** One command, for any source and target, over files already
   captured. See **Load a capture** below.

A test of this path, and how to clear that test, is
Test and clear a source run (Edgar Intelligence daily-run runbook).

## Everything one new source needs, locally and then on AWS

A source is onboarded when it has run end to end on this machine and then on AWS. Do each step for the one source; none is
left for later. Record each result in the onboarding log.

**Onboarding writes configuration and runs the generic scripts; it never writes code.** A source is files under
`sources/`, lines in the registration files and the commands named below. A step that seems to need a code edit
(a test's hardcoded list, a recorded answer typed by hand, a script that reads only the main checkout) is a gap in a
generic script: stop, write the ticket for the script, and ask before coding. Two gaps are open today: step 3's lists and
recorded answers.

**Locally**
1. **Write the source** into `sources/<source>/` (data-onboarding): reader, silver spec, `inputs.yaml`, Mapping Document.
   The Mapping Document needs `openpyxl` in the environment that runs `rules mapdoc --root rules --only <source> write`.
   For commands accepting `--root`, pass `<worktree>/rules`, the rules directory whose sibling is `sources/`.
   `edgar-warehouse doctor` reports the selected rules root; require the worktree being checked.
2. **Register it where the runs read it**, each a line or a block, never a copy of another source:
   `rules/source-sequence.yaml` (order and dependencies), `rules/load-jobs.yaml` (the step; a step with no measured
   critical path has no priority), `destination/authorised_data_sharing.yaml` and `sources/managed-mirror.yaml` (each
   silver table, in sorted order), `sources/providers.yaml` and the registry row in `PROVIDERS.md` (the provider's own
   facts), and the recorded steps in `tests/unit/load_target_steps.json` (written from the target's shape, never typed).
3. **Regenerate what the change shifts; type nothing.** A change to a kind's fields moves its Mapping Document
   (`rules mapdoc --root rules write`, all documents at once) and the recorded answers that hash its records (the mapper
   outcomes, the cohort hash, the mastering records fixture). Those answers are written by running the failing test once
   and recording what it produced, never edited by hand; a source that adds a silver table or step also shifts the tests
   that name every source or step. Run `tests/unit` once before pushing: CI runs all of them and each missed list is another round.
4. **Read real captured files through the reader** and compare its row count with an independent count of the same
   files; then load once into a disposable store ([LOAD.md](../data-onboarding/LOAD.md)) and read back the silver
   table's count. A silver table whose key a later capture folder lists again (a record in a provider's recent list) is
   `upsert`: a later capture restates fields (an acceptance time, a primary document), which an append table refuses as a changed row.

**Shared capture and coverage**

- Reuse another source's completed capture when it contains this reader's required files. Add the retained initial delivery
  and recurring folder pattern to this source's `inputs.yaml`; a delivery pattern alone does not prove a delivery exists.
- State whether the reader covers recent records, a date interval or complete history. A summary's older-page references
  are missing inputs until captured and read. Record the operator's scope; track excluded history separately.
- For an index-led delivery, reconcile every selected index key with the reader's output for that delivery. A successful
  capture with skipped responses is not complete. Keep missing keys and counts private and report their count as a blocker.
- Choose the capture for this target's fields. A metadata target can reuse metadata captures; a provider's separate bulk
  product is needed only when the approved target requires its contents. Respect provider and identifier-download restrictions.

**On AWS**
5. **Merge, then publish the image of the merge commit.** The build publishes to the first registry; when ECR has no
   push role, publish from this machine (aws-snowflake-operations, "Publishing from this machine").
6. **Point the load machine at the image, without Terraform** (`infra/load-pipeline/aws-image.sh <commit>`): a new
   source changes the image only, so it registers a new task definition revision and points the run state machine at
   it. `aws-deploy.sh` (Terraform) is for a change to the machine itself (roles, networks, sizes, secrets) and fails when
   the logins secret is scheduled for deletion. Restore the logins secret before the load and schedule its deletion
   after the catalog publish; a load that makes no provider request needs no identity secret.
7. **Create the silver table** on the hosted store (`infra/scripts/deploy-silver.sh <owner.env>`): a load creates none. A spec that changed after its table was created is refused; if only `load_mode` or `why`
   differ, the table's shape is unchanged and the registry's record is the only thing to update (a ticket asks that
   `register` accept it).
8. **Add the table to the managed mirror before the load** (data-platform HOSTED-MIRRORING, "Add a table to the existing
   mirror"): the readiness gate refuses a load while the mirror differs from its record.
9. **Run one execution of just the source's step** (`{"steps": ["<step>"]}`, HOSTED-LOADS), then read the step's loaded
   count against the local count.
10. **Publish the catalog** (`infra/load-pipeline/aws-catalog.sh <run>`) and read the source's pipeline back.
