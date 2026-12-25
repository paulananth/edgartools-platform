# Amended monthly fund reports hold no holdings

Status: open

Found by a graded question on short positions (data-gaps 39). A fund's N-PORT report for a month end can be amended
months later. The hosted store holds the amendment's report row and none of its holdings, so "the latest report" of
that fund has no holdings and the fund drops out of every holdings figure.

Measured on the hosted store, month end March 31, 2026: 24 latest reports hold no holdings, 23 of them amending a
report that does. Two of the funds would be among the ten with the largest short positions. The likely cause, not yet
checked: holdings are loaded for one filing quarter's delivery and the amendments were filed later.

## Parts

- [ ] Root cause, on the captured deliveries on this machine
- [ ] Fix in the load or the reading, and reload what it names
- [ ] `Learning → skill`
