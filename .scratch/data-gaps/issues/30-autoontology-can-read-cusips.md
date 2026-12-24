# AutoOntology's login can read CUSIPs, and an answer showed them

Status: open

Operator: "cusip can be stored but can't be exposed". Found grading AutoOntology (2026-12-24): when the lookup of
security names passed the chat's time limit, one answer listed the securities by CUSIP instead. The master views mask a
CUSIP; the silver holding tables, which the same login reads, do not.

## Checklist

- [ ] List every column the AutoOntology login reads that holds a CUSIP
- [ ] Keep those columns from that login, without losing the joins that answers need
- [ ] An answer asking for a CUSIP gets none, shown by a test
- [ ] Learning → skill
