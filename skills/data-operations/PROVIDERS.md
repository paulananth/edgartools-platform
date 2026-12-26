# Provider registry

Where each source's data comes from, and what its provider says about it. Read this before any research on a provider:
the answer is in each ark's provider rows, and a fact marked unverified is the only thing left to look up. Research reads documentation pages,
never data files, and asks the operator before each request to a provider.

## How to use it

- **Authority** is the provider's own page. A search result, a blog or our own code is never the authority.
- **Unverified** means no provider page we could read states it. Settle it by reading the page in a browser, then edit
  the row; never copy a search snippet into a row as fact.
- **Access is not a licence.** A free public page, or a download that works anonymously, proves one download and nothing about
  automated extraction, database compilation or redistribution. Read the provider's full terms in the page itself (a text-only view can
  drop collapsed clauses) and record the rights as unverified until a page states them; obtain the dataset's own agreement before an
  automated load.
- **A page's update date does not date each file it links,** and a publication date is not an effective date. An account or member
  number is a source-specific role, not a company's or an entity's identifier.
- **A service a provider has retired is not onboarded;** read the registry that took over its data. An aggregate report is weak
  evidence for an entity's identity, and a regulated public feed may withhold the party's identity altogether.
- **The rows** are each ark's `destination/providers.<ark>.md`: its sources, its providers and its own reference sets.
- **A provider's hosts are its registry entry.** `sources/providers.yaml` lists each provider's hosts (one shared
  request rate across them) under `providers`, with `identity: email` when its requests must carry a contact email.
  A feed and a capture file name their provider; a request reaches only the hosts it lists, and no host belongs to two.
- A new source gets a row in the same change that onboards it. A row names the page, what it publishes, how to learn
  what changed, cadence, access rules, our capture and what is still unverified.
- The reading notes behind the rows, with fetch logs and the checks a person would run, are the repository files
  `docs/research/sec-sources-authority.md`, `docs/research/non-sec-sources-authority.md` and
  `docs/research/sec-file-lists.md`.
- For a quarterly archive with selected or excluded members, follow [Quarterly archive deliveries](QUARTERLY-DELIVERIES.md).

- A source with a provider row may also have an entry in `sources/providers.yaml`: the catalog publish shows that entry on the
  source's pipeline service and its pipelines, so a steward sees the provider, authoritative page, cadence and access
  rules beside the lineage. The entry copies the row's settled facts and carries no unverified one; edit both together.
  An entry holds no `<word>`: the catalog server reads it as a tag and drops it, so the published text reads back different and the publish stops. Adding a source to the file is a block of text and no code; nothing compares an entry with its row.

## SEC bulk files

The SEC publishes one zip of every company's submissions and one of every company's XBRL facts, rebuilt nightly, one JSON file
a company (`CIK##########.json`). Each download is one request and needs the operator's permission. Capture listed companies
from a downloaded zip with no further request: `sec_daily_capture.py --source <source> --ciks <file> --zip <zip>`, which
writes the `named` folder each company source loads, dated by the zip's own newest member. A capture by filing date
(`--since`) leaves out companies that have figures and stopped filing: take those by `--ciks`, from the companies the facts
tables name with no Company.

## Filings' main documents, in bulk

A filing's main document is named by the submissions list, not by the daily index. For many filings of permitted forms and
dates, from the bulk submissions file held: `python <this skill>/scripts/filing_requests.py` writes one request a filing and
one manifest a quarter (it sends nothing), then `python <this skill>/scripts/fetch_filings.py --source <source> <quarter
folders>` fetches them into the capture files the load reads. It skips what is held, so it runs again after a stop, and writes
a folder's receipts once every filing is fetched or missing. It is one process with its own rate: count every other capture of
the provider running against the same limit. The `provider.capture` unit route writes a run's records for each request and
suits tens of filings, not thousands: every capture of one provider shares one lease, so more lanes queue on it.
