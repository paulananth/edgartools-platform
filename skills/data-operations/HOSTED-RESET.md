# Hosted reset: clear the stores, keep the mirror, load fresh

Use this page to empty the hosted MDM, RDM, Silver, Bookkeeping and Change
Journal stores and rebuild them from source before a full load. It never
touches the instance, the `data`, `control` and `config` databases, Rules,
roles, captures, local run files, or the Snowflake mirror and its target.
"Clear hosted Postgres" means exactly this: the store schemas that
`infra/scripts/reset-hosted-tables.py` lists, never the databases or the instance.

| | Items |
| --- | --- |
| Dropped | The store schemas it lists and their objects, one reviewed checklist per store |
| Rebuilt from source | The same schemas and tables, grants, Silver outputs, published RDM codes |
| Kept; never renamed, retired or replaced | Instance, the `data`, `control` and `config` databases, Rules, roles and logins, captures, local run files, mirror `edgartools_mirror`, its target, its CDC slot and publication |

Reset drops. Initialization creates. Neither starts a load.

## Approvals

| Action | Needs the operator's words |
| --- | --- |
| Dropping those schemas | Yes: the exact words in step 3, for the checklists and digests shown |
| Waiving MDM, Silver or RDM backups, or the rehearsal | Yes: written, stated in the report with the approval |
| Applying the add-only rebind, or adding mirror tables | Yes: the checklist shown (with its digest, for the rebind) |
| Suspend, resume, restart and refresh inside an approved reset | No |
| Restart outside a reset, any table removal, mirror drop | Yes |
| Starting the load | The operator's request for it, after `READY` |
| Rebuilding RDM alone | Yes: dropping the `rdm` schema and taking its table out of the mirror |

RDM restore publishes the pinned codes under the standing approval in the
approval record; it asks nothing new.

An approval covers only the scope, digest and target shown with it. Ask one
specific question only when two readings change what is dropped, removed or
started. Claude asks that question through the built-in AskUserQuestion tool; the approval to drop stays the operator's own typed words.

## Reading the request

Read live state first (run status, mirror status, listing, rebind checklist), then
take the smallest step that fits.

| Operator says | Do |
| --- | --- |
| "Clear for a fresh load" | This page from step 1 |
| "Rebuild RDM" | [Rebuild RDM alone](#rebuild-rdm-alone) |
| "Continue" | `$CLEAR status --run-id <id>`; run the next unfinished step |
| "Sync tables to the mirror" | Inside a clear run: steps 6-7. Otherwise read the listing, run the add-only procedure in [Hosted mirroring](../data-platform/HOSTED-MIRRORING.md#add-a-table-to-the-existing-mirror) and read back. Ask if the operator also means removals |
| "Add new tables to the mirror" | That add-only procedure |
| "Keep everything intact" | Only add-only mirror changes |

## Stop conditions

Stop on the first refusal, blocked session, missing receipt or incomplete
readback. A changed checklist, or a checklist unit the run already completed, means
start a new run (step 2) and review again. Never work around a stop by hand,
by terminating a session, or by editing PostgreSQL replication objects. To
abandon a run after step 1, resume the mirror (`$MS resume | $MR`), confirm
`$MS status | $MR` shows `ACTIVE`, and tell the operator production was left
unchanged.

## Before you start

- Run from a checkout of current `main`: `uv sync --extra s3 --extra mdm-runtime --extra mirror`. Commands use `uv run --no-sync`.
- Backups: either one `pg_restore`-listable dump each for MDM, Silver and RDM, or the operator's written waiver.
- Rehearsal: before first production use, qualify on a disposable source and mirror ([isolated qualification](../data-platform/SINGLE-DATABASE-ICEBERG.md)), or record the operator's waiver. If the scripts cannot be pointed at the disposable target, say so and ask for the waiver. A waiver never skips preflight, plan review, suspension or readback.

```bash
STORES_DIR="$HOME/.config/bezalel/hosted"
export STORES="$STORES_DIR" STORES_FOLDER="$STORES_DIR"
set +x; set -a; . "$STORES_DIR/owner.env"; set +a
OPS="<data-operations skill>/scripts"          # installed skill folders; in a checkout, skills/data-operations and skills/data-platform
EXPO="<data-platform skill>/scripts/exposure"
MS="uv run --no-sync python $EXPO/mirror_sql.py"      # prints SQL
MR="uv run --no-sync python $EXPO/mirror_run.py"      # runs SQL from stdin as the mirror operator
CLEAR="uv run --no-sync bezalel hosted-store-clear-progress"
```

Progress lives in `$STORES_DIR/clear-runs/<RUN_ID>`. Read-only monitor:
`uv run --no-sync bezalel hosted-store-clear-preview --run-id "$RUN_ID" --stores-folder "$STORES_DIR"`.

## Steps

1. **Stop.** Stop loads and every client that can reconnect to `data` or
   `control`. Resolve running, waiting and blocked Bookkeeping runs and leases
   (see Stopping loads in [Hosted loads](HOSTED-LOADS.md)). Suspend the mirror:
   `$MS suspend | $MR`. Then `$MS status | $MR` must show `SUSPENDED`.
   Suspension pauses apply but leaves the CDC slot, so PostgreSQL refuses
   `DROP DATABASE`; that is why reset drops schemas.
2. **Prepare.** `RUN_ID=$($CLEAR start --stores-folder "$STORES_DIR")` (it prints the ID).
   - Preflight: `uv run --no-sync python "$OPS/readiness.py" --stores "$STORES_DIR" --progress-run-id "$RUN_ID" --progress-step preflight`; require `CLEAR PREFLIGHT READY` (it defers only `MIRRORED`).
   - Backups: `$CLEAR verify-backups --run-id "$RUN_ID" --stores-folder "$STORES_DIR" --mdm-dump <f> --silver-dump <f> --rdm-dump <f>`, or `$CLEAR waive-backups --run-id "$RUN_ID" --stores-folder "$STORES_DIR" --store mdm --store silver --store rdm --words "<operator's waiver>"`.
   - Checklists, for each store the script's `--store` takes (`--help`): `uv run --no-sync python infra/scripts/reset-hosted-tables.py --store <store> --drop-schema --progress-run-id "$RUN_ID"`. It reads the live inventory, prints the checklist and digest, and refuses dependents outside the schema.
   - Record suspension: `$MS status | $MR --progress-run-id "$RUN_ID" --progress-unit suspended --stores-folder "$STORES_DIR"`.
3. **Ask.** Show target, the checklists and digests, the backup decision, and
   the rehearsal result or waiver. Ask: **"Do you approve dropping these
   store schemas and their objects using the checklists shown, keeping the
   PostgreSQL databases, Rules and the existing Snowflake mirror? The reset does
   not recreate tables."** Record the operator's exact words.
4. **Reset.** One reviewed checklist at a time:
   `uv run --no-sync python infra/scripts/reset-hosted-tables.py --store <store> --drop-schema --apply --with-suspended-mirror --progress-run-id "$RUN_ID" --checklist-sha256 <that store's digest> --words "<exact approval>"`.
   Stop each blocking client at its source.
5. **Initialize from source.** `bash infra/scripts/reinitialize-hosted-stores.sh "$STORES_DIR" "$RUN_ID"`. Then hand the new schemas to the deployment group, with no load running: the data-platform skill's `provision_hosted_store.py --service <pg service>` (lists), then `--confirm`.
   It requires every one of those drops verified, recreates the schemas and tables, reapplies
   Bookkeeping worker grants, deploys Silver, and restores and verifies the
   published RDM codes. It leaves Rules and the mirror unchanged.
6. **Rebind the same mirror.** Recreated tables get new PostgreSQL identities,
   so the publication keeps only bindings that survived. Checklist:
   `$MR --rebind-publication --stores-folder "$STORES_DIR"`
   prints the missing approved tables and a digest. After the operator approves
   that add-only checklist, apply it:
   `$MR --rebind-publication --stores-folder "$STORES_DIR" --apply --checklist-sha256 <digest> --progress-run-id "$RUN_ID" --progress-unit reconciled`.
   It refuses extra bindings and runs only after suspend, reset, initialize and
   RDM steps are complete. Then restart and record it:
   `$MS restart | $MR --stores-folder "$STORES_DIR" --progress-run-id "$RUN_ID" --progress-unit restarted`.
   Restart takes a fresh snapshot and clears the change feed; it is not proof of sync.
7. **Sync and verify.** First `$MS status | $MR` must show `ACTIVE`; if it
   shows `SUSPENDED`, run `$MS resume | $MR`. Then `uv run --no-sync python "$EXPO/mirror_refresh.py"`
   requests an apply now. It exits 1 on a Snowflake refusal or when no apply is
   seen within its minutes; the second is not a failure of the mirror, so read
   back either way:
   `$MS verify | $MR --stores-folder "$STORES_DIR" --progress-run-id "$RUN_ID" --progress-unit readback`.
   Pass only with exact managed membership and every table `REPLICATING`.
   `ACTIVE`, a refresh receipt or exact source bindings alone do not pass. A
   table missing from the listing is added by the add-only procedure; one still
   `SNAPSHOTTING` is waited out and read back again. Keep loads off until it
   passes. Do not repeat rebind or restart to force a pass.
8. **Enable loading.** `verified` in `sources/managed-mirror.yaml` records the
   last passing readback. If the file disagrees with the readback you just ran,
   correct it and merge that change to `main`: the loader image is built from `main`.
   Initialize leaves Rules unchanged, so a new commit's merge rules may not be deployed: source the rules deployer's file and run
   `bezalel rules deploy --check --root install/rules`; when it says `deployed: false`, run the same command without `--check`
   (it adds the policy and writes nothing else).
   Then run `uv run --no-sync python "$OPS/readiness.py" --stores "$STORES_DIR" --progress-run-id "$RUN_ID" --progress-step readiness`;
   it must print the line `READY: a load may start`. Only then, on the operator's request, publish what changed (`aws-publish.sh`,
   `aws-deploy.sh`) and start one execution of `edgartools-prod-load-run` under a fresh name ([Where a load runs](HOSTED-LOADS.md#where-a-load-runs)).
   The load rechecks readiness in the loader image first and refreshes the mirror last. Report the load's actual status;
   initialization is not a load.

## Rebuild RDM alone

RDM is rebuilt from git without a reset: the other stores keep their rows and the mirror keeps running. No load runs and no Bookkeeping run is open.

1. **Git holds everything.** Every published version the store holds matches its pin under `rules/reference/published/`. A version git does not hold
   is lost by the drop: stop and ask. Copy the `rdm` tables to a private folder.
2. **Mirror.** Take RDM's published codes out (its `<schema.table>` is listed in `sources/managed-mirror.yaml`) ([One mirrored table](../data-platform/HOSTED-MIRRORING.md#one-mirrored-table-is-made-again-at-the-source)).
3. **Drop**, as the deployment login, in one transaction: each view of the `reference` schema, then the `rdm` schema with its objects.
4. **Tables**, as the owner login, from a checkout with the rules assembled: `bezalel rdm init --runtime-role rdm_runtime`.
5. **Hand over**, so the group owns the new schema: the data-platform skill's `provision_hosted_store.py --service <pg service>` (lists), then `--confirm`.
6. **Codes**, as the loader: `scripts/dev/reload_rdm.py`.
7. **Views**, as the deployment login: `bezalel rdm reference`.
8. **Readers.** The drop takes the grants with it. Run the auto-ontology skill's `catalog-readers.py --config infra/catalog-sources.json
   --owner-env <owner.env> --reader-env <catalog reader file>`: it keeps the password the file holds.
9. **Mirror.** Add the table back and read the mirror back.
10. **Read back** the version and code counts, the group's ownership of `rdm`, each reader's right to select every `reference` view, then the
    [AutoOntology check](../auto-ontology/SKILL.md#check-a-running-autoontology) and the [feed](../auto-ontology/SKILL.md#feed-definitions-what-an-insight-claims) of `reference`. Delete the copy of step 1 once these pass.

## Rehearsal

Check that the resolved source and mirror are disposable, and get approval for
billable test resources first. With synthetic rows, run the same reset,
initialization and restart. Pass only when the same mirror and target show
exactly the expected tables in `REPLICATING`, the old rows are absent, and a
new committed row reaches the base mirror table. A dry-run checklist is not a pass.
