# The Section 13(f) official list as a silver table

Type: task
Status: open
Blocked by:

## Question

Read the provider's quarterly official list of Section 13(f) securities (CUSIP, issuer, class, Added or Deleted status) into a silver table and compare each new quarter with the held one by the status flag. The request for the list and its page needs the operator's permission; no list has been read.

## Checklist

- [x] Operator's permission for the list's request recorded: "27 approved" (2026-12-03 08:14 ET). One request each for the page and the newest quarter's text file; layout and counts read, no value kept
- [x] Operator ruling recorded (2026-12-03 08:14 ET): a CUSIP is never in RDM (RDM is stored in full, published to git and mirrored), so the list is a silver table with a `personal` CUSIP column, not a code set
- [ ] Capture file for the quarterly text files, reader, silver spec, and a new quarter compared by the added flag and by absence from the last quarter (the file has an asterisk for added and no deleted flag)
- [x] Learning → skill: data-modeling hard stops, data-profiling CODE-SETS and security-master say a CUSIP is never in RDM (2026-12-03 08:14 ET)
