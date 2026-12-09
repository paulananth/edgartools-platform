# Every silver table is filled by configuration only

Status: open

## Destination

No silver table is built by Python code. The five tables `company_split`, `company_line_item`,
`company_line_item_input`, `company_measure` and `company_measure_input` are declared in their silver specs and rules
files, run as load jobs, and `edgar_warehouse/financials/` is gone (operator, 2026-12-09: "I expect every table is
filled using only configuration").

## Notes

- The platform is database neutral (operator, 2026-12-09): no rules file or engine path names a database.
- Domain: silver tables built from other silver tables (`silver.derive`, `workers/silver_derive.py`); skills
  `company-financials`, `data-onboarding`, `refining-rules`, `data-operations`, `bookkeeping`.
- Onboarding rule: configuration only, ticket first, ask before coding. Approving these tickets is the go-ahead.
- Proof per table: one run on a disposable store (`local-test-stores.py up`) whose rows equal the rows the Python build
  gives today, answers written into the test once while the two agree; then the Python is deleted.
- Order of work: 01 first; 02 to 04 each after 01, in any order (04 after 03 because measures read line items); 05 last.
- The Python builds stay in place until the table's ticket proves its configured build; each ticket deletes its own code.

## Decisions so far

- [A silver table built from other silver tables is declared in its spec](issues/01-derived-table-declared-in-its-spec.md): a `build` written as data (no SQL text), compiled for PostgreSQL or MySQL; a unit with no `build` runs it

## Not yet specified

- Master-side code that is not a table: SEC-to-GLEIF name-matching passes (`mdm/waterfall.py`,
  `waterfall_passes.py`), named identifier normalizers (`mdm/adapters.py`), GLEIF publication formats and attestation
  version (`mdm/gleif_publication.py`). Whether these are in scope is the operator's call.

## Out of scope

- Gold views, the mirror list and any new table.
