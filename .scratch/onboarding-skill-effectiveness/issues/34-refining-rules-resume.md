# refining-rules: Make progress resumable

Type: task
Status: resolved
Priority: P2
Blocked by: 04, 22, 28, 33
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [refining-rules](../../../skills/refining-rules/SKILL.md)
Step: 4 of 6
Skill dependencies: data-onboarding, data-quality
Applicability: Conditional: the proposed onboarding work changes an existing source or matching policy.

## Question

What evidence allows another session to resume this phase without repeating completed work or trusting stale results?

## Scope and evidence

Use the existing onboarding log or task record as the common progress record, not a new independent state store per skill. Record baseline and candidate digests, changed obligations, carried-forward proof and remaining affected cases. Define when unchanged evidence is reused, invalidated or blocked; retain unfinished work explicitly.

A handoff must identify the next owning skill: data-onboarding only for genuinely new parts; data-operations for execution.

Start from skills/refining-rules/SKILL.md: Shared with Data Onboarding, change-mapping, change-quality, change-matching, check and load. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make progress resumable](./04-data-platform-resume.md); [data-onboarding: Make progress resumable](./22-data-onboarding-resume.md); [data-quality: Make progress resumable](./28-data-quality-resume.md); [refining-rules: Make the entrypoint executable](./33-refining-rules-entrypoint.md)

Priority rationale: Conditional path for existing-source revisions.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Specify resume, invalidate and blocked conditions for baseline and candidate digests, changed obligations, carried-forward proof and remaining affected cases. See [Resume a live revision](../../../skills/mdm-engineering/REFINING-RULES.md#resume-a-live-revision). (2026-12-12 21:54 ET)
- [x] Resume a staged interruption from the recorded artifacts and identify exactly the first unfinished action. The offline route selected Data Operations' disposable proof handoff from matching baseline and candidate artifacts. (2026-12-12 21:54 ET)
- [x] Show changed inputs cannot reuse stale proof and unchanged inputs do not repeat completed work. Replacing only the reader bytes changed the selected owner to Refining Rules; unchanged bytes skipped both checked actions. See [Staged interruption](#staged-interruption). (2026-12-12 21:54 ET)
- [x] Publish the scoped change and evidence in [Resume Refining Rules from the shared source log](https://github.com/paulananth/edgartools-platform/pull/2629). All 224 scoped Hatchet checks, both offline routes and the Markdown link, checklist and whitespace checks passed. (2026-12-12 21:56 ET)
- [x] Learning → skill: [Resume a live revision](../../../skills/mdm-engineering/REFINING-RULES.md#resume-a-live-revision) separates the approved baseline, intended candidate and covered cases, so an unchanged workbook cannot conceal stale reader proof. Verified by the two offline routes. (2026-12-12 21:54 ET)

## Answer

Use the [existing source log and shared Resume record](../../../skills/data-platform/RESUME.md#the-record).
The [Refining Rules evidence](../../../skills/mdm-engineering/REFINING-RULES.md#resume-a-live-revision)
records both versions, the inputs each obligation used, and the proof
reference or unchecked case for each result. Reuse dependency-matched
evidence; reopen only affected actions for changed intent; stop on missing
or damaged prerequisites. Operations owns execution and readback; an
independently new part goes to Data Onboarding.

The repository entrypoint resolves to the shared MDM Engineering guide.
At baseline `a19b11f23`, its SHA-256 prefix `19fc09b4` matched the installed
entrypoint before edits. Only the isolated repository copy was edited.

## Staged interruption

Use the [retained insider filing revision](33-refining-rules-entrypoint.md#retained-walkthrough)
to stage a stop after the configured changes and workbook checks, before
Data Operations takes the candidate. The staged `Source` references
pre-revision `abe6e8d5d` and candidate `a19b11f23`; the walkthrough
compared four baseline and five candidate artifact SHA-256 hashes. The
candidate adds a way to fill missing filing rows while preserving
`report_filing` grain. That outcome, unchanged existing filing results and
unchanged replay are obligations for the pending proof, not facts verified
for this candidate. The historical disposable proof retains its own scope
and is not carried forward as current execution evidence.

| Evidence checked at the interruption | First unfinished action |
| --- | --- |
| The baseline and all candidate artifact bytes matched the staged record. | `edgar-warehouse plan route --request -` selected **Data Operations: qualify the checked candidate on a disposable store before reporting stored effects**. It skipped the recorded baseline and candidate checks. Verify the capture, reference pins and readiness before running anything. |
| The same intended change used an alternate retained reader from `a718184d1`. Its SHA-256 prefix was `9eae35861d21`, not the candidate's `f18e5cccd2f1`. All other compared candidate artifacts, including the workbook, matched. | The same command selected **Refining Rules: revalidate the candidate reader and remeasure its affected cases**. The earlier baseline stayed reusable; prior results do not qualify the changed reader. |
| A required original capture, rule pin or run record is absent or unreadable. | **Blocked**, by the evidence owner. This is a document stop condition, not a third command execution. |

The offline router consumes checked hash-match and completion flags; it does
not verify artifact bytes, check authorization or execute the next action.
This walkthrough checked public configuration and workbook artifacts, not
private captures, stored results, or an interrupted live run. No load,
provider request or Rules switch-on ran.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
