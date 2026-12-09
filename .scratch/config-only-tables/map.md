# Every silver table is filled by configuration only

Status: open

## Destination

No silver table is built by Python code. The five tables `company_split`, `company_line_item`,
`company_line_item_input`, `company_measure` and `company_measure_input` are declared in their silver specs and rules
files, run as load jobs, and `edgar_warehouse/financials/` is gone (operator, 2026-12-09: "I expect every table is
filled using only configuration").

## Notes

- Domain: silver tables built from other silver tables (`silver.derive`, `workers/silver_derive.py`); skills
  `company-financials`, `data-onboarding`, `refining-rules`, `data-operations`, `bookkeeping`.
- Onboarding rule: configuration only, ticket first, ask before coding. Approving these tickets is the go-ahead.
- Proof per table: one run on a disposable store (`local-test-stores.py up`) whose rows equal the rows the Python build
  gives today, answers written into the test once while the two agree; then the Python is deleted.
- Master-side tickets (operator, 2026-12-09: ticket the code that is not a table): 06, 07 and 09 start at once; 08 after 07.
  Stored ids and pinned versions must come out byte-identical, so each ticket proves its output equal on real values.
- Order of work: 01 first; 02 to 04 each after 01, in any order (04 after 03 because measures read line items); 05 last.
- The Python builds stay in place until the table's ticket proves its configured build; each ticket deletes its own code.

## Decisions so far

## Not yet specified

- Nothing yet. Tickets 06 to 09 cover the master-side code (identifier formats, name-matching inputs, the waterfall
  assignment, GLEIF publication proof); any further code found while working them is added here.

## Out of scope

- Gold views, the mirror list and any new table.
