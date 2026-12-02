# SEC 13F filing metadata: older history

Type: task
Status: open
Blocked by: approved historical scope and capture design; provider requests require separate permission.

## Scope

The operator scoped ticket 05 to recent filings and daily updates, with older history tracked separately. The retained ten-manager sample references 22 older submissions pages in six documents. The configured metadata reader reads `filings.recent`; neither those references nor a successful recent load proves historical completeness.

Use skills, configuration and existing generic scripts. A missing generic capability is a separate code ticket, not permission to add a source-specific script. No holdings, official securities list or CUSIP download is authorized by this ticket.

## Checklist

- [ ] Decide the historical date/population scope and record MDM, RDM and Silver decisions
- [ ] Inventory retained older pages and reconcile declared page counts and dates without provider requests
- [ ] Configure an existing generic capture/reader path, or identify its owning capability ticket; obtain permission before provider requests
- [ ] Prove historical and recent filing keys, counts and overlapping publications on a disposable store; unchanged replay selects zero
- [ ] Complete hosted load, mirror and catalog readback using the same approved configuration
- [ ] Learning → skill
