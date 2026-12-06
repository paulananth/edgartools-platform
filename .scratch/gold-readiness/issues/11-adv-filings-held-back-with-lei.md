# Why 95 listed ADV filings are held back from the filings master

Status: open
Priority: P3
Type: research

Found by ticket 08. 95 filings that `adv_custody` names are in no `iapd.adv.filings.v2` binding and not in `set_aside`; 30 of them are in
the captured filings base files, named, with a CRD and a SEC file number, and 24 of those 30 carry an LEI (80%, against 20% of all
filings). Gold is not blocked: the custody link declares 0.98 and 99.53% resolve.

## Question

What reason does the mastering store hold for these filings, and is the LEI the cause?

## Parts

- [ ] Read the hosted mastering store's held-back records, read-only, counts by reason for `iapd.adv.filings.v2`, and compare with the 95.
- [ ] Decide the owner (mastering rule, source rule or none) and record the recommendation here. The operator decides.
- [ ] Learning → skill: none, or the line the finding changes.
