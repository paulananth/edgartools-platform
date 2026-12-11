# Operationalize a source

## Accept an onboarded source

Accept the checked configuration, agreed mappings, declared targets and
capture provenance from onboarding. Data Operations owns initial operational
proof and reconciliation; reuse matching initial-load and zero-work replay
evidence, or qualify the missing scope before operational acceptance.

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

## Operationalize every domain

Do this after the five schemas are current, for every domain. A domain is one
source directory under `sources` together with every entity kind that
source's merge policy names. Walk all of them. Two named kinds are not
the whole list.

1. **Stores.** Confirm the five schemas in **Apply store DDL** and Rules are
   current on the selected engine. Route a dialect refusal as missing engine
   support; retain that target's blocker while independent targets proceed.
2. **MDM, per domain.** Follow **Configuration promotion** in the Edgar Intelligence CI/CD runbook for
   that source and its merge policy. Read back the active version. A domain
   whose source or policy is still a draft, or whose activation is refused,
   stays blocked. Record the refusal and go on to the next domain. Loading
   entities waits until that version is the active proven one.
3. **RDM, per domain.** A new store's RDM is empty: restore every published code set from git with
   `scripts/rdm_restore_published.py` in this skill
   (with the runtime connection from [Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment);
   it drafts, approves under the operator's standing ruling (no approval is asked), publishes and checks each version's sha256
   against its `pin.json`, and exits 1 naming any that differs). Then `edgar-warehouse rdm list`, then
   `edgar-warehouse rdm describe <code set>` for every code set that domain
   pins. A published version is operational. A missing or draft code set is a
   blocker for that domain: route it through data-profiling's RDM steps
   (`rdm draft`, `rdm diff`, operator `rdm approve`, `rdm publish`). Leave the
   code set unpublished until those words exist. A code set keeps one version: publishing deletes the
   one it replaces, `rdm retire` removes it, and `edgar-warehouse rdm prune [<code set>]` cleans a store an earlier build left with more.
4. **Check the silver tables.** Data-onboarding registers each part's approved spec
   ([TARGETS.md](../data-onboarding/TARGETS.md)); this skill creates none. For each part,
   `edgar-warehouse silver created <spec>` then `edgar-warehouse silver describe <table>` with the runtime login.
   Report a table only after its registry entry, comments and restricted grants read back. A part with no
   approved spec, a table not created, or a pipeline silver step
   with no worker, stays blocked and is reported. A source whose target has a
   `silver.land` step lands through it; `silver land` stays the manual write
   for a table whose source has none
   ([data-onboarding](../data-onboarding/SKILL.md), Two targets).

A domain is operational when its MDM source and merge policy are the active
proven versions, every code set it pins is published in RDM, and every approved
silver spec is a registered table. Report one line per domain: operational, or
the blocker. The recurring loop below then loads that domain's entities from a
finished delivery. This section does not download, does not invent a command,
and does not mark a blocked domain complete.

### Reload RDM from the published code sets

`rules/reference/published/<set>/<version>/` keeps a version's codes and sha256, not the code set's
own words or where its codes came from. An empty RDM database is reloaded from those files with
`PYTHONPATH=. uv run python scripts/dev/reload_rdm.py` (the RDM login from the environment). It
drafts each version, approves it under the operator's reload words, publishes it into a temporary
folder and refuses unless the bytes equal the file and its pin; a version already held is left
alone. Each set's words and source are in `WORDS` in that script, and in RDM itself (`edgar-warehouse
rdm describe <code set>`: its authority and the evidence of its first version). Publishing a code set
adds its entry in `WORDS` in the same change; a skill whose domain uses the set names its source (the
skills of the domain carry a section "RDM code sets and their sources").

A stopped local store starts again only from the checkout that owns it
(`identity.json`, `owner`), and only when that checkout's baseline migration is
the one the store was built with: `up` stops at "Installed migration checksum
differs" otherwise, with the container running but its env files still naming
the old port. Such a store is not upgraded in place; master into a fresh store
instead of rebuilding one that holds other work's data.
