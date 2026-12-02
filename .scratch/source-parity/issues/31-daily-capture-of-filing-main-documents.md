# A daily capture of the main document of each prospectus and registration filing

Type: grilling
Status: open
Blocked by:

## Question

`sec.prospectus` (424B1 to 424B5) and `sec.registration` (S-1 and F-1 originals) read each filing's main document. The operator's rule is that SEC requests for these documents are permitted filing by filing, and a main document's name comes from the company submissions (`primaryDocument`), not from the day's form index. A daily capture file cannot join two captures. Decide: may the daily capture request every such filing the index names (changing the per-filing rule), and where does the main document's name come from (the day's company submissions folder, or the filing's directory listing with a rule to pick the main document). Then write the capture files.

## Checklist

- [ ] Operator's decision on the per-filing rule recorded
- [ ] Source of the main document's name decided
- [ ] Capture files, daily inputs lines, real day, disposable load, hosted run
- [ ] Learning → skill: none, or the line changed
