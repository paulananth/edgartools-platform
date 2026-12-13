# Ticket 42: the unit tests prove kinds and merging, not every source

Status: resolved

Operator, 2026-12-04 07:58 ET: "why unit and mdm tests take 22 mins not acceptable"; "we dont have to test each source only kinds and merging".

Measured (CI log of the last run, 4184 tests, 965 s): three catalog tests took 194 s, 169 s and 158 s each because they read every source file once per step pipeline (188 times, about 0.5 s each); a dozen more took 12 to 13 s each by building the whole catalog or mapping documents of all 25 sources.

## Parts

- [x] The three loop tests read each rules file once (they went from about 520 s together on CI to about 9 s locally) (2026-12-04 07:58 ET)
- [x] The generic catalog and coverage tests walk three representative sources (a mastering company, a silver filing, a master feed) through one shared small rules set; each source's own files stay checked by `rules check` and `rules mapdoc check` when it is onboarded (2026-12-04 07:58 ET)
- [x] `test_one_shape` reads the targets once (280 cases: 64 s on one process locally, about 8 s each on CI before) (2026-12-04 08:18 ET)
- [x] Inventory both suites by failure and map retained behavior to existing or migrated checks in Coverage inventory. (2026-12-13 07:14 ET)
- [x] Preserve core checks and extract shared fixtures with offline capture isolation, verified by 93 offline cases and 34 targeted PostgreSQL acceptance cases. (2026-12-13 07:14 ET)
- [x] Replace the suite directories and update the required gate, commands and skills, verified by the architecture CI inventory test. (2026-12-13 07:14 ET)
- [x] Prove retained changes with failing faults and restored passes, and verify all fixture imports. The fault evidence below passed and pytest collected 1,870 cases. (2026-12-13 07:14 ET)
- [x] Verified all 12 required jobs on implementation head `0183be5ce` in [CI run 49108205350](https://github.com/paulananth/edgartools-platform/actions/runs/49108205350). The replacement job took 1m 37s versus 8m 43s. From workflow start to gate completion, the run took 8m 07s versus 8m 50s (2026-12-13 07:23 ET).
- [x] Learning → skill: testing, “Which tests to run” records core contracts, real-store acceptance, and onboarding checks. (2026-12-13 07:14 ET)

## Worktree approval

The operator approved detaching the clean worktree for closed, unmerged PR
#2511 at its existing commit (2026-12-13 07:14 ET). The branch and commit were verified at
`7a2417de2` and the detached worktree still has that commit.

## Coverage inventory

The approved baseline, CI run [49063545963](https://github.com/paulananth/edgartools-platform/actions/runs/49063545963),
ran 4,588 passing cases and one skip in the combined job. The implementation
base has 192 Unit test modules and 55 MDM test modules.

| Failure in the workflow | Proof used by the gate |
| --- | --- |
| Configured reads return wrong rows, accept truncated data, leak partial output, or ignore a dataset reading | Engine acceptance for format, archive, projection, reduction and nested combine. PostgreSQL Company target and batch input exercise captured files, registered readings and durable assertions. |
| Acquisition can write without authorization, accept evidence drift, or duplicate captured work during recovery | Configured capture integration exercises restricted roles, Journal outages, expired claims, durable evidence and reconciliation. The transport contract checks the boundary before HTTP. |
| A configured load chooses the wrong documents, skips a changed reading, or starts a second run instead of resuming | Engine and PostgreSQL target acceptance reads receipt-bound inputs. Load recovery contracts cover the CLI orchestration boundary. Change Journal integration and its adapter matrix check replay and altered delivery identity. |
| Matching creates an extra identity, merges the wrong one, drops identifiers or binds the wrong source records | `test_mastering_join_create_merge.py::test_two_found_are_merged_the_older_kept_and_nothing_is_lost` checks the winner, aliases, complete links and persisted decisions in each adapter. The matrix covers ambiguity, splits, steward overrides, precedence, withheld identifiers and different entity kinds. |
| A retry duplicates durable mastering writes, or a failed write changes durable state | `test_mastering_decisions.py::test_a_creation_by_a_name_rule_is_recorded_and_a_replay_writes_nothing_twice`, Bookkeeping completion and read recovery, Journal recovery and Silver delivery/migration acceptance. |
| A worker receives an unreadable or corrupted batch | Offline preparation contract checks record count, contents, checkpoints and digest. PostgreSQL batch input rejects out-of-scope, mismatched and short members; Company target acceptance runs real preparation through a byte-limited split. |
| A packaged migration is omitted; a restricted login can alter a store or skip its deployment protocol | PostgreSQL MDM receipts, installed bundle migrations, deployment role checks, and per-store recovery of populated databases in the adapter matrix. |
| Published records, links or classifications differ from what the stores or rules declare | RDM publication and Silver storage readback, PostgreSQL exposure manifest acceptance, one invented-source Catalog publication with readback, and SQL execution over invented Gold rows. |

Source inventories, fixed repository counts, copied fixture or fake values,
display text, documentation paths, setup or monitoring presentation, and
repeated provider permutations have no core replacement. Each real source's
configuration is validated by its onboarding commands. Generic reader,
matching, security, persistence and publication risks remain in the cases
above. Shared inputs used by surviving engine, integration and adapter cases
are in `tests/support`.

## Fault evidence

Each listed fault was introduced in the code or inputs under test. The named
case failed and passed again after restoration.

| Retained case | Fault caught |
| --- | --- |
| `test_a_capture_in_s3_is_read_where_it_is_and_only_the_objects_asked_for` | S3 reader selects a different object. |
| `test_a_captured_object_that_differs_from_its_receipt_is_refused` | Capture reader stops authenticating against its receipt. |
| `test_catalog_reads_back_the_configured_table_and_reports_drift` | Catalog omits a configured dataset or ignores readback column drift. |
| `test_invented_kind_and_profile_are_loaded_without_engine_edits` | Evidence ignores a kind supplied by configuration. |
| `test_a_failed_dependency_blocks_its_descendants_but_leaves_other_loads_ready` | A failed prerequisite does not block downstream loads transitively. |
| `test_a_rebuilt_store_cannot_inherit_completed_loads_at_the_same_address` | A rebuilt store inherits another generation’s completion state. |
| `test_a_run_left_open_is_finished_before_anything_new` | Loader leaves a resumable run in place. |
| `test_a_blocked_run_stops_the_load_before_anything_is_submitted` | Loader ignores a blocked run under the same rules. |
| `test_preparation_chunks_rows_and_verifies_every_records_file` | Preparer overfills a batch; verifier accepts changed records. |
| `test_authority_failure_never_gets` | Capture attempts HTTP after authorization is denied. |
| `test_changed_contract_identity_is_refused_with_replacement_guidance` | Contract identity can change in place. |
| `test_merge_rule_steps_require_a_new_version_when_existing_rule_changes` | Matching rule steps can change under a deployed version. |
| `test_a_renewal_that_cannot_reach_bookkeeping_is_tried_again` | Worker abandons renewal after one transient outage. |
| `test_a_refused_lease_stops_the_work_at_once` | A worker keeps working after losing its lease. |
| `test_declaration_alone_does_not_activate_a_verdict` | Activation ignores the approved version. |
| `test_a_policy_refuses_a_step_the_worker_cannot_execute` | Registration accepts a rule the worker cannot evaluate. |
| `test_a_policy_refuses_activation_of_an_undeclared_verdict` | Activation accepts a verdict the rule cannot emit. |
| `test_the_published_fact_retains_its_grain_and_resolves_master_links` | A holding from a joint filing resolves to the wrong reserved manager. |
| `test_gold_publishes_canonical_dimensions_and_dates` | A merged-away master appears as its own published dimension. |
| `test_gold_reports_an_unresolved_link_until_the_value_has_a_master` | The published link check accepts an unresolved key. |
| `test_gold_masks_security_identifiers_in_facts_and_dimensions` | Publication exposes raw Security identifiers. |
| `test_mdm_init_records_every_packaged_schema_migration` | A packaged SQL migration is absent from the installed receipts. |
