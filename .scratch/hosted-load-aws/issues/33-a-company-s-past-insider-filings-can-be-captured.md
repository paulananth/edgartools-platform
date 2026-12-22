# A company's past insider filings can be captured

Status: open
Type: feature

Operator, 2026-12-08: "Find root cause" of the thin insider data, then "Yes" to the capture change and its requests.

Root cause: only a sample folder (August and September 2026) and daily folders from November 30 were ever captured;
no step collected a company's earlier filings. Every captured filing of the company checked was in Gold, so nothing
was lost in loading.

## Parts

- [x] `sec_daily_capture.py --filing-list`: the filings a captured submissions file lists, of the capture file's forms, into `sec.ownership/company-*`; the daily and company captures share one document loop (GoF consult: that extraction, nothing else). Five new test cases failed first on the unknown option; 66 pass (2026-12-08 13:15 ET)
- [ ] Capture one company's listed filings (573 on a real plan, no request sent)
- [x] Before the hosted load: what orders a Person's values in the merge when older filings arrive later (2026-12-22 12:07 ET): each filing is a record of its
  own, the source's priority comes first, then the record's stated time, and a tie goes to the record key (`survivorship.rs`, `rank`), so the
  order filings arrive in changes nothing; a daily folder ranks by its filing day
- [ ] Load that folder from the Mac into the hosted store, finish, and read back from Gold
- [x] Reviews, `reviewer` (Haiku): GoF nothing; Standards: checked patches and no counted repo content (fixed); Spec: a second capture of a company on one day raised a traceback (test failed first with `FileExistsError`, now refused with exit 2, no request) (2026-12-08 13:16 ET)
- [ ] Before the hosted load: one filing held by two folders under different CIK keys counts once in silver and Gold (not checked)
- [ ] The list's older pages are not read (before September 2020 for the company checked)
- [ ] Each source states how far back its captured data goes
- [ ] Learning → skill
