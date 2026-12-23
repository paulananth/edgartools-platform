# Operationalize a source

## Accept an onboarded source

Accept the checked configuration, agreed mappings, declared targets and
capture provenance from onboarding. Data Operations owns initial operational
proof and reconciliation; reuse matching initial-load and zero-work replay
evidence, or qualify the missing scope before operational acceptance.
A source is accepted once its declared [coverage](../data-onboarding/LOAD.md#capture-a-daily-capture-is-a-file) is captured. For less,
the operator's word is recorded in a ticket that its capture file names; a first capture alone is never the whole source.

Qualify the declared targets through the supported load command with a
receipted fixture in a disposable store. Account for every file per target
and verify the stored keys, links and exact processed-file receipts
independently. An unchanged replay on the same store generation must leave
those results unchanged and create no run. Test the generation gate with a
different database on the same instance without submitting work there.

A missing receipt manifest is a capture-owner blocker, not an empty
delivery. For a recoverable landing failure, read back earlier writes and
confirm the failed step's rows and processed-file receipts are absent before
retry. After removing the blocker, verify completion of the original frozen
run, the retained extract, and the exact final rows and receipts. A worker
can re-enter without duplicating a stored effect; unchanged receipts alone
do not prove a worker was skipped.

1. Follow **Operationalize every domain** for active processing versions, RDM
   dependencies and registered Silver tables.
2. Record the operational owner, approved capture method and request scope,
   delivery cadence, freshness threshold and expected delivery completeness in
   the source runbook. Keep unknown provider cadence explicit; define how it is
   checked before promising freshness.
3. Hand load-job configuration to [Bookkeeping](../bookkeeping/SKILL.md)
   with the declared targets, dependency order and execution window. The
   capture producer retains its procedure. Use **Schedule a recurring load**
   with the operator's existing authorization for that scope.
4. Record monitoring for missing or stale deliveries, schema drift, failed or
   stalled runs and unresolved records, with the recovery/resume procedure and
   completion evidence required by **Operate the recurring loop**.

Report the source operational only after these entries and configured jobs are
verified. Configuration or a successful initial load alone leaves this handoff open.

## Resume from the source log

Use the [shared Resume record](../data-platform/RESUME.md#the-record) in the
existing source log. Use the existing task record for an operational task
without an onboarding or refining log. Record references, not a second copy
of scheduler, Bookkeeping or Journal state:

| Field | Data Operations evidence |
| --- | --- |
| Source | Source and target, capture reference and receipt manifest hash, the Rules version and reference pins used by the proof. |
| Configured connection names | Selected environment and duties; store identity and generation from the load state where applicable. Compare the `chain store` marker with the selected data store's current identity and generation; a run label or an address alone cannot establish a match. Confirm the control and Journal duties separately. |
| Phase | Run ID by target and references to file accounting, worker evidence, exact Journal matches and independent stored readback. Record verified MDM and Silver counts by destination with their bounded key scope and proof references; label unchecked counts and missing evidence explicitly. |
| Owning skill and Next action | The first unchecked or reopened operation, the owner, and any blocker. Keep later work unchecked until its own evidence is verified. |

- **Reuse** matching proof when the store generation, capture, Rules and
  pins match, and the referenced run, receipts and destination evidence
  still support its result. Hand off completed work without repeating it.
  Continue a finishable run only when its original frozen scope is readable.
- **Reopen** destination readiness and stored-result claims when the store
  generation changes, even at the same address. Preserve the old state
  file and readback as historical evidence. For a changed intended capture
  or Rules version, reopen only dependent work and its checks. Preserve
  the original run and pins; a change to authoring Rules alone does not
  replace a finishable frozen run.
- **Block** the affected action when the generation cannot be established
  for a claim that depends on it, required artifacts are missing or
  mismatched, or authorization is absent. Read current state before acting;
  a scheduler that preserves a state file during an unreadable generation
  does not prove that its old completion still applies.
  Treat another operator's active run as a dependency; do not take it over.

Data Operations owns the remaining load or readback. Use
[Bookkeeping recovery](../bookkeeping/RECOVERY.md#resume-from-the-source-log)
for the same frozen run at its configured grain. Route committed delivery
only to its producer through the
[Journal procedure](../change-journal/SPEC.md#resume-from-the-source-log).
After stored results and required checks are verified, hand off the actual
run state and verified outcomes to the separately authorized catalog
procedure; a pending publication does not reopen the load.

## Operationalize every domain

Do this after the store schemas are current, for every domain. A domain is one
source directory under `sources` together with every entity type that
source's merge policy names. Walk all of them. Two named entity types are not
the whole list.

1. **Stores.** Confirm the store schemas in **Apply store DDL** and Rules are
   current on the selected engine. Route a dialect refusal as missing engine
   support; retain that target's blocker while independent targets proceed.
2. **MDM, per domain.** Use authorized configuration promotion and
   [Data Platform's activation gate](../data-platform/SKILL.md#hard-stops).
   Read back the active version. A draft, refused activation or missing proof
   blocks the affected domain; let independent domains proceed.
3. **RDM, per domain.** For an authorized restore to an empty RDM store,
   [Reload RDM from the published code sets](#reload-rdm-from-the-published-code-sets) restores only published versions from
   Git and checks their `pin.json` hashes. The standing restore ruling covers
   those exact versions, not a new or changed code set. Use `bezalel rdm list`
   and `bezalel rdm describe <code set>` to read back the required
   pin. A missing or draft pin blocks the dependent domain; route a new
   version to the [RDM procedure](../data-profiling/CODE-SETS.md#reference-data-a-draft-code-set-in-rdm).
   Retirement and pruning are separate store actions.
4. **Check the silver tables.** Data-onboarding registers each part's approved spec
   ([TARGETS.md](../data-onboarding/TARGETS.md)); this skill creates none. For each part,
   `bezalel silver created <spec>...` (one answer for each spec) then `bezalel silver describe <table>` with the runtime login.
   Report a table only after its registry entry, comments and restricted grants read back. A part with no
   approved spec, a table not created, or a pipeline silver step
   with no worker, stays blocked and is reported. A source whose target has a
   `silver.land` step lands through it. Use `silver land` only for a
   separately authorized manual table without a configured landing target,
   not to bypass a missing worker.

A domain is operational when its MDM source and merge policy are the active
proven versions, every code set it pins is published in RDM, and every approved
silver spec is a registered table. Report one line per domain: operational, or
the blocker. The recurring loop below then loads that domain's entities from a
finished delivery. This section does not download, does not invent a command,
and does not mark a blocked domain complete.

### Reload RDM from the published code sets

RDM is the record of a code set: its codes, what it is, its source, where it is used and its hints.
`rules/reference/published/<set>/<version>/` keeps a version's codes and sha256 only, so this script is the one path that
rebuilds RDM: no other loads it, or the words are lost. An empty RDM database is reloaded from those files with
`PYTHONPATH=. uv run python scripts/dev/reload_rdm.py` (the RDM login from the environment). It
drafts each version, approves it under the operator's reload words, publishes it into a temporary
folder and refuses unless the bytes equal the file and its pin; a version already held is left
alone. Each set's words and source are in `WORDS` in that script, and in RDM itself (`bezalel
rdm describe <code set>`: its authority and the evidence of its first version). Publishing a code set
adds its entry in `WORDS` in the same change; a skill whose domain uses the set names its source (the
skills of the domain carry a section "RDM code sets and their sources").

A stopped local store starts again only from the checkout that owns it
(`identity.json`, `owner`), and only when that checkout's baseline migration is
the one the store was built with: `up` stops at "Installed migration checksum
differs" otherwise, with the container running but its env files still naming
the old port. Such a store is not upgraded in place; master into a fresh store
instead of rebuilding one that holds other work's data.
