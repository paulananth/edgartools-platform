# Quarterly archive deliveries

Use this when a source loads selected tables from a provider's quarterly archive.
Apply [the acquisition boundary](../data-onboarding/HANDOFF.md) before making any request.

## Separate the retained proof from the next delivery

1. Inventory the declared capture and its receipts. Independently count the required archive members and their join keys;
   use only those members for profiling. A file name or a page listing a quarter proves no capture completeness.
   Inspect captured README and schema/dictionary members before requesting provider documentation. Use that delivery's
   definitions, primary keys and numeric precision/scale; leave unstated units unknown rather than inventing a currency.
2. Run the source's configured target through [INSTALL-SOURCE](INSTALL-SOURCE.md). Reconcile stored, mastered, deferred and
   repeated outcomes to the source's record grain, not the archive's transaction-row count. Verify unchanged replay selects
   zero documents. Record the source, quarter, target, run, processing identity, counts and retained evidence location.
3. Record MDM, RDM and Silver decisions separately. Master attributes stay on their master; Silver may be none. Retained
   raw provenance and source keys support verification without duplicating master fields in a Silver table.
4. Hand the result to [operationalization](OPERATIONALIZE.md). A passing quarter qualifies those inputs; it does not provide
   the next quarter's acquisition method, delivery completeness, freshness monitoring or schedule.

## A later quarter holds earlier periods

A quarterly archive holds what was **filed** in that quarter: an amendment there replaces a report of an earlier period, with
its details. So a target that reads a report's details takes them from every later quarter's file held, as well as the quarter
of the period; a report list loaded from all files beside details loaded from one leaves amended reports empty. After the
load, count the latest reports that have no details, by filing quarter: none is the pass.

## Several periods at once

One subpipeline loads its deliveries one after another, on one lane. A backfill of several periods whose rows are written by
each filing's own key takes one subpipeline for each period, each `concurrent: true`, so the lanes take them together. A
master load stays one subpipeline: its periods merge into the same masters.
A period listed by name is left out of the pattern that would take it too; the coverage check counts it as held.

## Capture only the approved scope

- Use [Data Profiling](../data-profiling/SKILL.md) to distinguish user-facing identifier masking from an acquisition exclusion.
- Read the provider registry first. A documentation request authorizes that page only; archive, member and request-method
  probes need their own authorized request scope. Record the operator's words and generated ET completion stamp in the log.
- If a prohibited field exists in another archive member, selecting members during parsing does not exclude it from the
  download. Request only permitted provider files, or use an existing verified selective-member capture capability. Do not
  download the full archive and discard excluded members afterward.
- A page listing only archive links does not prove that separate-member delivery or HTTP range requests are supported.
  Keep that capability unverified until an authorized probe proves it. A server returning a full response to a range request
  must not cause excluded bytes to be downloaded.
- Discover current capture commands through CLI help. If the approved method needs a missing capability, keep acquisition
  unchecked and ticket the generic script gap. Never label it "none needed" merely because one retained quarter loads.

## Accept a completed quarter

Require immutable member bytes, receipt sizes/hashes, source and period identity, acquisition provenance, the required member
inventory, join-key accounting and explicit missing/unread outcomes. Use the existing capture producer and delivery metadata
contract; do not hand-write receipts to declare an incomplete provider delivery complete. Establish publication order through
the source's supported delivery facts/revision mechanism before allowing overlapping quarterly records into a recurring load.

Only then declare the delivery in `inputs.yaml` and run its target. An input folder pattern discovers completed deliveries;
it acquires nothing. A hosted run also waits for the existing execution to end; never change its image or logins secret while
another source uses them. Keep acquisition, onboarding qualification and recurring operational readiness separate in the log.
