# Revenue taken from a small part of it, or from a bank's concept

Status: open
Type: task
Kind: loader

Found by grading AutoOntology on Claude Sonnet 5.6 (2026-12-24). Two causes, read from the filed facts on the hosted store:

- A filer files a small `Revenues` beside the real sales total, and the list tries `Revenues` first: 1,485 company-years flagged,
  536 of them (234 companies) with a total more than twice the picked one.
- A filer files goods sales and no services sales: the sum needed both, so the list fell to a bank's concept. 21 company-years of 4
  companies hold an industry figure smaller than their goods sales.

Operator: "fix the data first, add dq rules and capture these issues when loading"; asked whether loading should take the larger
total, "Yes, over 2x (Recommended)". The question's words said "the same filing"; the rule reads the latest copy of each total
filed for the period, which is what was counted and what the example company needs.

- [x] A total over `switch_over` times the order's first figure is taken and marked (`test_a_total_more_than_twice_the_first_is_taken_and_marked`, failed first: 100 picked, flag true) (2026-12-24 15:03 ET)
- [x] Goods sales alone are revenue (`test_goods_sales_alone_are_revenue_ahead_of_a_banks_concept`, failed first: 3 from the bank concept) (2026-12-24 15:03 ET)
- [x] The load counts flagged and replaced figures; `in_set` reads a BOOLEAN column (`test_a_list_check_reads_a_true_or_false_column_and_counts_the_rows_outside_it`, failed first: `Blocked`) (2026-12-24 15:03 ET)
- [ ] The hosted store holds the new map and its figures are rebuilt
- [x] Learning → skill: company-financials (a total over twice the picked one is taken), data-quality (`in_set` on BOOLEAN) (2026-12-24 15:03 ET)
