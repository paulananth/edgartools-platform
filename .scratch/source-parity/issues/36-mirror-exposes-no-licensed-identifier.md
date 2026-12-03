# The mirror copies no licensed identifier in clear to a consumer

Type: task
Status: open
Blocked by:

## Question

Gold views mask a CUSIP (ticket 29), but the mirror is also read directly: the silver `thirteenf_holding.cusip` and
`nport_holding.security_key` columns, the `mdm.mastering_identifier` rows of the `cusip` namespace and the master's body hold it
in clear. Decide how a direct reader is kept from it: leave those columns out of the mirror's list, a Snowflake masking
policy on them, or a view in between. A mirror or grant change: ask first.

## Checklist

- [ ] The way chosen and approved
- [ ] Applied and read back on the hosted mirror: no clear CUSIP for a direct reader
- [ ] Learning → skill: HOSTED-MIRRORING.md, or "none"
