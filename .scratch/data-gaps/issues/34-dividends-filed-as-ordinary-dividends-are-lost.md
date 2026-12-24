# Dividends filed as ordinary dividends are not read

Status: open

The `dividends_paid` line item does not try `us-gaap:PaymentsOfOrdinaryDividends`, so a company that files its
dividend under it has no dividend figure and reads as paying none. Measured 2026-12-24 on the local store: of 106
companies with over 1 billion US dollars of fiscal 2025 net income and no dividend figure, 18 filed that concept.
Some others file only a total in the equity statement.

## Checklist

- [ ] Where the concept belongs in the order, against research 01 and the outside standard
- [ ] The map tries it, the figures are rebuilt
- [ ] Learning → skill
