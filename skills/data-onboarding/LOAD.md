# check and load: the files are the rules

Part of the `data-onboarding` skill: [SKILL.md](SKILL.md) says when to read this.

The files under `rules/` are the rules. A person or an agent assembles them by hand; nothing is saved,
proved, approved or activated before a run. A run freezes the files it is given under the digest of their
content, and the Rules Database records that digest, so the rules a past run used can always be read.

## Check the changed Rules documents

For one source, run its scoped offline check:

```bash
bezalel rules check --source <name>
```

This loads that source as a run would. The unfiltered `rules check` scans the
whole Rules tree; use it for a full-tree validation, not a narrow edit. The
local commit guard validates changed `source.yaml`/`quality.yaml`, merge and
pipeline documents, and checks Dataset Contract identity. It does not parse
unrelated Source Extract files; run their owner-specific tests when they
change. CI retains full-tree validation. A refusal in an unchanged
document is not a reason to weaken or rewrite it during an unrelated change.

For a mapping or a quality rule you want to see at work first, run the configured rules over a few invented
files with `tests/support/source_chain.py` (`read`, `combine`, `prepare`, then `records`). The test keeps
only what is its own: the files, each artifact's context and lookups, and the preparation keys.

## Prove the configured path

Agree on observable Given–When–Then outcomes before adding scenario tests.
Use receipted invented files in the source's actual format. Put source
differences in the input, contracts, pins and registered table specs, not in
test-specific readers, workers or matching rules.

- **Load and reconcile.** With Data Operations, run the applicable targets
  through [the normal load path](#load-one-command-safe-to-rerun) on a
  disposable store. Seed only prerequisites. Read back exact record and
  fact keys, master bindings and relationship endpoints, and any codes
  interpreted through a published pin. Account for every expected row,
  including refusals and unresolved links. An offline check, a writer-only
  test or a run marked complete does not prove those stored outcomes.
- **Replay unchanged.** Keep the capture, processing identity and
  destination fixed. Require zero new documents and no new run; compare
  stored identities, relationships, bindings and fact rows before and after.
  A stable row count alone can hide replaced rows or links.
- **Resume an interrupted build.** Use the [source log](HANDOFF.md#resume-an-onboarding-part).
  With matching inputs, take the first unchecked action. Change one input
  to show that its dependent evidence reopens while independent checks
  remain reusable. State whether this is a staged walkthrough or a live
  recovery test.

Record the outcomes and their limits in the source log. Route an outcome
the shared path cannot express to its owner; do not compensate in the fixture.

## capture: a daily capture is a file

`sources/<source>/capture.yaml` names the capture folder, the index rows to
select by form, and one rule per document: the URL and the file name inside the folder, as templates over the row's
fields, with `unique_by` for one document per unit, `expand` for a document whose file names a listing gives, `once` for a
document fetched once a run, and `on_missing: stop|skip` (`skip` counts a listed file the provider does not have; use it for
filings, or one absent file loses its whole day). The daily capture script in `scripts/ops/` runs it
(`--source <source>`; its header lists every key and field), and the file's own URLs are the approved ones. The reader must
select only the files it reads (`files:` on its pass), since each folder also holds its index. Add the daily `folders:`
line to the source's `inputs.yaml`, capture one real day into a disposable folder, and load it once.

Each captured folder states its `coverage` once, in the capture file of one source that reads it: the folder names, how often a
period is published, the first one held and when one is due (the keys are in the header of the data-operations skill's
`capture_coverage.py`). A folder captured by hand has a capture file with only the provider, the folder and the coverage. A load
stops on a due period with no complete folder and no ticket, and names it. History left for later is a ticket named in `before` or `known`.

A source whose files a provider lists in a JSON file (a monthly bulk file) says `listing` in its capture file, not `forms`:
the listing's URL, the path to its items (`*` takes every value of a mapping), the field and expression that pick a file, and
a folder name for each (`monthly-{end:.6}`). The script's `--checklist` then sends one request, the listing, and names the
deliveries to capture; nothing is pasted by hand. Find the listing in the provider's own documentation or in the source's
captured files, never by guessing an address.

An HTML publication listing selects candidate links by XPath (`format: html`). Select broadly enough to surface changed
publication names, and let the filename pattern refuse them; a narrow XPath can silently hide a changed delivery.
Named year/quarter groups identify calendar-quarter deliveries. A listing checklist reads the provider page: obtain permission
for that request before `--checklist`; archive requests have their own scope.

**The Mac runs only the schedule.** Nothing is downloaded to the Mac: a production capture writes straight to the bronze
bucket (`--captures s3://<bucket>/load/captures`), never to a folder on the machine that is copied up later. What the Mac
holds is the schedule that starts the capture; the capture's rules, folders and inputs, and the load, are configuration in the
repository. A disposable local folder proves one real day before the first hosted run, then it is deleted. A source that
needs anything else on the Mac is a gap in the generic scripts: write the ticket and ask.

## Prove a reader before it replaces anything

- **Compare with the prior answer, never only with a second reader.** Two readers that share one configuration share its typo: a field
  path spelled unlike the source lost a field and the two agreed. Keep the prior output's hashes: a lost field changes them.
- **Put the awkward valid cases through both:** text in a CDATA block, namespaced attributes, a literal stand-in text (`none`, `nan`) the
  old reader blanked, a whitespace-only value one reader keeps and another turns to null. Compare each with one golden projection.
- **Then put the same mutations through both:** wrong root, malformed document, wrong namespace, a DTD declaration, a missing header, a
  wrong record count, a duplicate header. A reader that returns an empty success where the old one refuses is not equivalent.
- **Equivalence covers what a reader owns beyond the projection:** scope and deletion deferrals, the failure reason, assertion identifiers and
  time normalization, size bounds, hash checks and complete evidence. A probe on bounded synthetic fixtures proves the cases it holds and
  no more, and a passing test that shows an incompatibility is no evidence of equivalence. Keep classification, address interpretation,
  array expansion, aggregation and validation in code until a replacement preserves each observed behaviour.
- **Choose the parser by the bytes' syntax.** An HTML document needs an HTML parser (it recovers from errors and ignores namespaces); an
  XML document needs an XML parser (an error is fatal). Each fails differently on the other's bytes.
- **Port to a faster implementation only where the bytes are large, the parse repeats and the rules are mechanical,** and measure first; the
  work after the bytes are read (classification, name repair, unit rules) stays in code unless a measurement shows the bytes are the cost:
  fresh processes, several trials in rotated order, the median and the range, the machine's other load noted. A gain across separate
  runs is not a cause, and a speed ratio counts only when both sides produce the same output. A prototype that matches does not switch
  production: the cutover is its own change.

## Prepare a new source for handoff

Keep the reader, approved Silver specs, inputs and Mapping Document under `sources/<source>/`. For commands accepting `--root`, use `<worktree>/rules` and confirm it in `bezalel doctor`. Record source dependencies in `rules/source-sequence.yaml` and hand the targets to Bookkeeping for `rules/load-jobs.yaml`. Record provider facts in `sources/providers.yaml` and the [provider registry](../data-operations/PROVIDERS.md). For Silver exposure, follow the [managed-mirror procedure](../data-platform/HOSTED-MIRRORING.md).

Reuse completed captures containing the required files. Declare the initial delivery and recurring folder pattern in `inputs.yaml`. Record approved coverage (recent, date interval, or full history); an uncaptured older page does not count. Reconcile every selected index key and reader count against retained files. Keep keys private and report missing counts. Use `upsert` when later captures restate fields for the same key.

Create and verify the source tables with [TARGETS.md](TARGETS.md) before the first load in an existing store. Hand Data Operations the configured targets, verified tables and delivery evidence. Route engine capability gaps to the owning skill.

## load: one command, safe to rerun

```bash
uv run --extra mdm python infra/scripts/local-test-stores.py up <store name>   # a disposable store, first time
bash infra/scripts/deploy-silver.sh <store name>   # its silver tables, first time: a load creates none
bezalel load --source <name> --target <target> --capture <capture folder> \
  --capture-run <run> --as-of <time> \
  --stores ~/.local/share/edgartools/local-tests/environments/<store name>
```

`--capture-run` is required. Give every fact the target's `run` declares (`--fact name=value`), as the capture states it: a
period the capture holds as an ISO instant is refused as a quarter label. A time, as `--as-of` or a fact, takes any offset
and is held in UTC (`2026-12-13T17:00:00+00:00`), so one instant is one input; a time without a timezone is refused.

`load` does the whole path for one source's target ([data-operations](../data-operations/SKILL.md#load-a-capture)):

1. It registers the source's Dataset Contracts from the files, in the config database's `rules` schema
   (`rules register --no-policy`; registering what is registered changes nothing). It registers no merge rule: the rules files'
   policy must already be deployed (`rules deploy`, [Master](../data-platform/SKILL.md#3-master)), or the load stops before it reads a document.
   In a disposable store, source its `governance.env` for `rules deploy --root install/rules` (the loader's `worker.env` is refused) and run
   `bash infra/scripts/deploy-silver.sh <store name>` first: a load creates no silver table.
2. It cuts the capture into bundles and leaves out every document the Change Journal holds as processed
   under these rules.
3. It submits each bundle (`rules run`) and drives it to `complete`.

**A load into a disposable store sources only that store's own `worker.env`** (`--stores` names its folder). A load that finds the catalog
settings (`OPENMETADATA_URL`, `OPENMETADATA_TOKEN`) in its environment sends the run's quality results to that catalog, so sourcing
`~/.config/bezalel/openmetadata.env` for a test load puts a disposable store's results on the real catalog's test cases. Leave those
variables out of a test load's script and shell (`env -u OPENMETADATA_URL -u OPENMETADATA_TOKEN` when a shell holds them), and read the
check counts from the load's own output. Only a load that is meant to publish results sources the catalog settings, and it says so first.

Load a new source into a disposable store first and read the counts; Data Operations loads it into the shared store after the handoff. A
second `load` of the same capture must find nothing to do: that is the whole repeat check, and it costs
seconds.

- **Load every source that can bind the same entities.** A rule that creates entities shows a duplicate only
  when the other sources whose records can match the same entities (by an identifier or by name) are loaded
  too.
- **A load that finds nothing to do builds no links.** Its links step runs only after it submits work, so a
  rerun, or a load that stopped before its links step, leaves the links table as it was: build it with
  `bezalel silver links` (the store's `worker.env` sourced) before counting links.
- **Count the links MDM accepts, not the links a contract writes.** Only the Merge Stage shows that a link
  resolves. A link with no stated start, from a publication that states no effective time, goes to review.
- **Configuration first.** Before proposing an engine change, find what the rules files already allow (a
  rule's `on_no_match`, a reading's `context`, a reduction's keys or `last`).
- **A merge-rule change moves pinned digests.** Other tests pin an entity type's policy digest, so run the whole MDM
  test folder (see Examples in SKILL.md), not only the tests that load the rules.
- **If a run hangs or is killed,** its container stays up. Remove it with `local-test-stores.py stop <name>`.
  Remove only the store your run created; the shared store's container stays.

## A new matching rule

A matching rule declared in a source's `merge.yaml` fires and sends its result to a Steward. It acts alone once
that file lists it under the entity type's `automatic`:

```yaml
- kind: <kind>
  family: <the rule's family>
  rule_id: <rule_id>
  rule_version: <the rule's version>
  verdict: <a verdict it emits>
```

Listed is on, and listing it is the operator's switch-on, given only when asked
(`CONTEXT.md`, "Rule Activation Approval"): never list a rule for them. An edited rule gets a new version, and the entry names it. An identifier matching rule also
needs its namespace's Identifier Contract in the entity type's file (authority, sources, normalizer, claim,
compatibility). `rules check` refuses an entry that does not hold, with the reason.

A new domain's order: the classification rule, then the identifier matching rule, then the source.

## Live acquisition

A run that names a feed (`rules run --feed <feed>`) makes requests to a provider. No request to a data
provider is made without the operator's permission for that request (`CLAUDE.md`, "Commits, PRs and secrets"); a load over
files already captured needs none.
