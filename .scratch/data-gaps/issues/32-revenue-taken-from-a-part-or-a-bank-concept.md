# Revenue taken from a small part of it, or from a bank's concept

Status: resolved
Type: task
Kind: loader

Found by grading AutoOntology on Claude Sonnet 5.6 (2026-12-24). Two causes, read from the filed facts on the hosted store:

- A filer files a small `Revenues` beside the real sales total, and the list tries `Revenues` first: 1,485 company-years flagged,
  536 of them (234 companies) with a total more than twice the picked one.
- A filer files goods sales and no services sales: the sum needed both, so the list fell to a bank's concept. 21 company-years of 4
  companies hold an industry figure smaller than their goods sales.

Operator: "fix the data first, add dq rules and capture these issues when loading"; asked whether loading should take the larger
total when the same filing holds one more than twice the picked one, "Yes, over 2x (Recommended)". Measured on the hosted store:
406 of the 536 cases (143 of 234 companies) have it in the same filing; the other 130 stay flagged.

- [x] A total over `switch_over` times the order's first figure is taken and marked (`test_a_total_more_than_twice_the_first_is_taken_and_marked`, failed first: 100 picked, flag true) (2026-12-24 15:03 ET)
- [x] Goods sales alone are revenue (`test_goods_sales_alone_are_revenue_ahead_of_a_banks_concept`, failed first: 3 from the bank concept) (2026-12-24 15:03 ET)
- [x] The load counts flagged and replaced figures; `in_set` reads a BOOLEAN column (`test_a_list_check_reads_a_true_or_false_column_and_counts_the_rows_outside_it`, failed first: `Blocked`) (2026-12-24 15:03 ET)
- [x] Review findings fixed: an insurer's premiums stay beside a small goods sale, services sales alone are revenue, a negative figure and another filing's total never switch, `switch_over` and `switch_flag` are checked (8 cases in `test_company_line_item_silver.py`, each failed first) (2026-12-24 15:11 ET)
- [x] A sum of goods and services is compared as one total, so neither part alone takes its place, and no total replaces a negative figure (3 cases, each failed first: 700, 1500 and 3) (2026-12-24 15:14 ET)
- [x] The hosted store holds the new map and its figures are rebuilt: in the rebuild of data-gaps 34 (2026-12-25 00:27 ET)
- [x] Learning → skill: company-financials (a total over twice the picked one is taken), data-quality (`in_set` on BOOLEAN) (2026-12-24 15:03 ET)
