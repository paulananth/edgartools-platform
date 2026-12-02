# sec.prospectus: the three decisions

Evidence: the retained folder holds one first-424B4 delivery; the hosted full run of every step read it again and loaded 0 documents (1 already loaded).

## MDM
None. The filer is found by its CIK; nothing is written to MDM.

## RDM
The cover's exchange wordings are already the `sec-cover-exchange` code set (8 wordings). The 424B form list is read as filed; its meaning needs an SEC page, which needs the operator's permission for the request.

## Silver
No change: `prospectus_offering`, `prospectus_cover_line` and `prospectus_underwriter`, all `append` today (ticket 28 moves them to `upsert`).

## Capture
No daily capture. The operator's rule is that SEC requests for prospectus documents are permitted filing by filing, and a document's address is its filing folder plus its primary document name, which comes from the company submissions, not from the form index. A daily capture would join two captures, which the capture file cannot do; it needs the operator's rule changed and a design, so it is a follow-up ticket, not a gap in configuration.
