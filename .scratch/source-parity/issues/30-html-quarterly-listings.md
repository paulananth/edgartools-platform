# Capture deliveries from HTML publication listings

Type: task
Status: resolved
Blocked by:

## Scope

The operator approved: "Implement the generic script capability". Extend the existing generic capture script to read HTML link attributes through configured XPath and filename patterns. Named year/quarter groups supply the quarter end used by date selection. Keep the JSON listing path and common immutable capture/receipt flow. No archive request is authorized by this ticket.

## Checklist

- [x] Operator approved the listing/capture seam: quarter selection, missing downloads and unchanged replay; pre-code GoF consult recommends normalization within the shared flow (2026-12-02 18:10 ET)
- [x] Operator resolved the overlap with: Take ownership and publish the reviewed change; publish only this reviewed HTML-listing diff, preserve the clean Claude worktree; its script edits are present on main (2026-12-02 18:12 ET)
- [x] HTML listings yield configured calendar quarters and reject unexpected/conflicting entries; new quarter test fails JSONDecodeError before implementation, passes after (2026-12-02 18:10 ET)
- [x] Missing download leaves no completed delivery; captured bytes/receipts survive unchanged replay with no document request; 94 capture/folder tests pass (2026-12-02 18:10 ET)
- [x] Scoped behavior tests, compile check and Standards/Spec/GoF review pass; inherited reviewers used because Haiku/Sonnet unavailable (2026-12-02 18:10 ET)
- [x] Learning → skill: companion onboarding LOAD guide documents broad publication selection, calendar-quarter identity and separate listing/archive request scope; 177 checks and three-axis review pass (2026-12-02 18:29 ET)
