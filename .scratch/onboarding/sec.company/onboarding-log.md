# sec.company: the three decisions

Measured on 3,000 captured company files of the all-filers folder (counts of files holding a non-empty value).

Top-level facts not on the master today: entity type (3,000), EIN (2,030), phone (2,072), former names (1,288), filer category (762), ticker and exchange lists (783), insider-transaction flags (3,000), the `flags` text (1), LEI (6, already a master identifier namespace).

## MDM

The company master keeps name, SIC, state of incorporation, fiscal year end, description, addresses and the name count. Entity type, EIN, phone, former names and filer category are facts about the company itself, so they belong on the master and nowhere else. The master has no EIN namespace today (the kind lists cik, lei and crd). Adding them is a kind change: ticket 21.

## RDM

Filer category and entity type are code lists. Their meanings come from SEC pages, which need the operator's permission for the request; deferred with the code sets of sec.filing.

## Silver

None. The facts above are the company's own, not a transaction's, and a master field is never copied into silver. Tickers belong on the security. The insider flags only say whether ownership filings exist; sec.ownership holds those filings.
