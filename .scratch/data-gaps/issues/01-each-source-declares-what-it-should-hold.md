# Each source declares what it should hold, and a load says what is missing

Type: task
Status: open
Kind: loader issue
Blocked by: none

The root cause of tickets 03, 04, 06, 07, 08 and 09, by five whys. The second answer has its own cause too, ticket 02. Read on the hosted store as the catalog reader, 2026-12-20.

1. **Why do answers miss data?** The files are not in the store. The loads read every file they were given (13F holdings: 52 of 52), so the loss is before the load.
2. **Why were the files not given?** Some were never captured (history before the first daily capture, and July to November 2026); some sit in a capture place the load did not read; one input is read by no load job.
3. **Why were they never captured?** A source was accepted on its first capture with history left to a later ticket ([13F filings](../../source-parity/issues/05-sec-thirteenf-filings.md): "older history tracked in ticket 25"), and each daily capture is started by hand ([the schedule](../../source-parity/issues/33-capture-schedule-on-the-mac.md) is open). The last daily folder is 2026-12-04.
4. **Why did nothing say so?** A check compares a load with the folders its patterns find. A pattern that finds nothing is nothing to load, so a load of 52 files out of 318,788 filings is green.
5. **Why can no check do better?** No source states what it should hold: no `inputs.yaml` or `capture.yaml` names a first period or a cadence, so "complete" cannot be computed. **This is the root cause.**

**Question asked:** The audit's `no captured folder` and `input no load takes`; no question, since a period never captured leaves no row to ask about.

## Checklist

- [ ] Each source's inputs state their coverage: the first period and how often one is published, beside the folder pattern; one shared reading of it for every source, no date in code
- [ ] Readiness names each expected period with no complete folder in the capture place, and the load stops on one
- [ ] The gap audit reports the same list, from the same reading
- [ ] An onboarded source is not accepted until its declared coverage is captured, or the operator's word for less is recorded in its file
- [ ] Proved on one source with a period removed: the check names it; with it restored, the check passes
- [ ] Learning → skill
