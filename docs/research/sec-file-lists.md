# SEC and Source File Lists for Daily Capture

Date: 2026-12-01
Scope: which lists of files or filings the SEC and the other sources we load publish, how often each refreshes, whether each documents a way to learn what changed, and the access rules that bound a capture. Documentation pages only. No data file, directory listing or index file was fetched.

## Executive conclusion

The SEC documents a complete, nightly list of every public filing: the **daily index** (one file per filing day, with form, company, master, XBRL and sitemap variants) and the **full index** (rebuilt weekly). The daily index is the only SEC list documented as a day-by-day "what was filed" list, and its nightly refresh (from about 10:00 p.m. ET) is the earliest documented signal. The submissions API is documented as updated throughout the day in real time, and the bulk `submissions.zip` and `companyfacts.zip` are republished nightly at about 3:00 a.m. ET. Our current design (read the daily index, then fetch each named company's submissions JSON) is consistent with what the SEC documents.

Three gaps matter for a daily capture. First, the SEC does not document HTTP conditional requests (ETag, If-Modified-Since) or compression for any of these endpoints. Second, the SEC documents **no** bulk file of changes: the only nightly bulk files are full-history zips. Third, the quarterly data sets (ownership, 13F, N-PORT, N-CEN, Form D, ADV, Financial Statement) carry a documented one-quarter lag or a monthly file, so they cannot serve as a daily change list.

The SEC's fair access policy caps each user at **10 requests per second** across all machines, asks automated tools not to crawl, and asks users to download only what they need. It does not document a User-Agent as a hard requirement (it asks users to declare one).

GLEIF documents a daily full file and four delta windows (8 hours, 24 hours, 7 days, 1 month), and a daily ISIN-to-LEI zip list. OpenFIGI documents an API only, with no file list. ISO 10383 publishes the current MIC list in several formats with a monthly schedule and no archive list. The OECD and the SEC cover-page exchange list could not be confirmed from a documentation page this session.

Every claim below is tagged **documented** (the owning SEC or source page states it), **not documented** (the owning page is silent), or **unverified** (traced only to a search snippet or not traced; the note says what was used).

## Method and fetch log

- Searches: WebSearch on sec.gov, gleif.org, openfigi.com, iso20022.org and oecd.org. Search snippets were used only to find URLs; any claim that rests on a snippet is marked unverified.
- Pages fetched (documentation only):
  1. [Accessing EDGAR Data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
  2. [EDGAR Application Programming Interfaces](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
  3. [SEC Developer Resources](https://www.sec.gov/about/developer-resources)
  4. [Form 13F Data Sets](https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets)
  5. [Insider Transactions Data Sets](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets)
  6. [Form N-PORT Data Sets](https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets)
  7. [Form N-CEN Data Sets](https://www.sec.gov/data-research/sec-markets-data/form-n-cen-data-sets)
  8. [Information About Registered Investment Advisers and Exempt Reporting Advisers](https://www.sec.gov/data-research/sec-markets-data/information-about-registered-investment-advisers-exempt-reporting-advisers)
  9. [IAPD compilation page](https://adviserinfo.sec.gov/compilation) (returned only a site header; content unverified)
  10. [Structured Disclosure RSS Feeds](https://www.sec.gov/data-research/structured-data/structured-disclosure-rss-feeds)
  11. [Financial Statement Data Sets](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets)
  12. [GLEIF: Download the Golden Copy and Delta Files](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy)
  13. [GLEIF: Download ISIN-to-LEI Relationship Files](https://www.gleif.org/en/lei-data/lei-mapping/download-isin-to-lei-relationship-files)
  14. [OpenFIGI API Documentation](https://www.openfigi.com/api/documentation)
  15. [ISO 20022: Market Identifier Codes](https://www.iso20022.org/market-identifier-codes)
  16. [Form D Data Sets](https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets)
  17. [EDGAR XBRL Guide (PDF)](https://www.sec.gov/files/edgar/filer-information/specifications/xbrl-guide.pdf) (binary PDF; text not extracted, so unverified)
- Failed fetches, not retried: a GLEIF Golden Copy specification PDF returned 404 at the URL the search returned (2026-11-03 v2.3), and a 2022 v2.2 PDF also returned 404. The OECD corporate tax page returned 403, so the OECD host was not requested again.
- Data files, directory listings and API responses: none fetched. The one GLEIF publication-list endpoint in our code was not requested.

## A. Lists the SEC publishes

### A1. Daily index and full index

- **Daily index** (`/Archives/edgar/daily-index/`): documented as "daily index files through the current year," covering "1994Q3 through the present," in form, company, master and XBRL types ([Accessing EDGAR Data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)). That no file exists for a non-trading day is unverified (a search snippet said so).
- **When published**: "Indexes incorporating the current business day's filings are updated nightly starting about 10:00 p.m., ET," and the update is usually finished within a few hours (documented, Accessing EDGAR Data).
- **Cut-offs**: filings after 5:30 p.m. ET are disseminated the next business day; Forms 3, 4 and 5 after 10:00 p.m. ET are disseminated the next business day (documented, Accessing EDGAR Data). A filing therefore appears in the day index of the business day after it was filed, or two business days later for Forms 3, 4 and 5 filed late in the evening.
- **Full index** (`/Archives/edgar/full-index/`): "compiling filings from the beginning of the current quarter through the previous business day" (documented). It is "rebuilt weekly, early on Saturday mornings" so that post-acceptance corrections are included (documented). "At the end of the quarter, the full index is rolled into a static quarterly index" (documented).
- **Corrections**: removals processed on later days "will not be reflected in any previous daily, feed, or oldload index" (documented, Accessing EDGAR Data). A daily-list consumer must therefore treat a day's index as append-only and reconcile deletions from the weekly full index.
- **Formats**: "Daily and quarterly EDGAR index files are available in html, xml and json" (documented, [Developer Resources](https://www.sec.gov/about/developer-resources)). Each index directory holds index.html, index.xml and index.json files that "are not visible through directory browsing" (documented, Accessing EDGAR Data).
- **Sort order**: the master index is "sorted by CIK" (documented). The sort order of the form and company indexes is unverified (a search snippet said form index is sorted by form type).

### A2. Per-filing and per-directory index files

- Per-filing index: the HTML form is `-index.html` (documented). The page uses that suffix and does not document `-index.htm`. Raw `.txt` (complete submission) and `.hdr.sgml` (SGML header) are documented.
- index.json: documented only as a per-directory file, not as a per-filing file (Accessing EDGAR Data).
- Directory browsing: "Directory browsing is allowed for CIK and accession-number directories," and the `/Archives/edgar/data/` root "is not browsable" (documented). The page says each directory's index files exist "to assist in automated crawling of these directories" (documented), but it does **not** state that directory listing is a supported way to enumerate all filings. Status: directory listing as an enumeration method is **not documented**.

### A3. Daily feed and oldloads archives

- `/Archives/edgar/Feed/`: "tar and gzip archive files" for each filing day (documented, Accessing EDGAR Data).
- `/Archives/edgar/Oldloads/`: "daily concatenated archive files" of public submissions with the filing header (documented, same page).
- Both carry index.html, index.xml and index.json per directory. The page gives no refresh time for these archives (not documented).

### A4. RSS and Atom feeds

- **Structured disclosure RSS** (XBRL filings): four feeds, "updated every ten minutes" Monday to Friday, 6 a.m. to 10 p.m. ET as the page states it ("EST") (documented, [Structured Disclosure RSS Feeds](https://www.sec.gov/data-research/structured-data/structured-disclosure-rss-feeds)). Feeds: US GAAP or IFRS financial statements; mutual fund risk/return; Inline XBRL; all XBRL. No item-count limit is stated on that page. Each entry gives company name, accession number, CIK, filing date and form type, plus a link to a zipped structured file. The page warns the content and format "may change without prior notice."
- **Monthly archive**: `/Archives/edgar/monthly/` holds "archival XBRL RSS files from April 2005" (documented, Accessing EDGAR Data and the RSS page).
- **Atom**: the fetched pages do not mention Atom. Status: **not documented** on the fetched pages.
- **Latest Filings RSS and per-form feeds**: not traced to a fetched page. The Webmaster FAQ, which the search returned, was not fetched. Status: **unverified**.

### A5. Submissions API

- Endpoint pattern: `data.sec.gov/submissions/CIK##########.json` (documented, [EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)).
- Update behaviour: "updated throughout the day, in real time, as submissions are disseminated," with "a typical processing delay of less than a second" (documented, EDGAR APIs).
- Large filers: the JSON carries "an array of additional JSON files" for older history (documented). That is not a separate manifest; the SEC does not document a manifest.
- Authentication: "do not require any authentication or API keys" (documented). Automated access "must comply with SEC.gov's Privacy and Security Policy" (documented).
- Conditional requests and compression: **not documented** on the EDGAR APIs page or the Developer Resources page.

### A6. Bulk nightly files

- `submissions.zip`: "the public EDGAR filing history for all filers from the Submissions API," "updated and republished nightly at approximately 3:00 a.m. ET" (documented, EDGAR APIs).
- `companyfacts.zip`: "all the data from the XBRL Frame API and the XBRL Company Facts API," recompiled nightly (documented, EDGAR APIs). The page does not state a clock time for it.
- These are full-history archives. The SEC documents no delta bulk file.

### A7. Company tickers files

- The Accessing EDGAR Data page names `company_tickers.json` (ticker, CIK, conformed company name), `company_tickers_exchange.json` (adds exchange) and `company_tickers_mf.json` (fund CIK, series, class, ticker). The page says the files are updated periodically but "do not guarantee accuracy or scope," and notes a path change from `/data/` to `/files/` with a redirect (documented).
- Refresh cadence: "periodically" only (documented). No timestamp or time-of-day is stated.
- A changed-file list: **not documented**.

## B. Which list to use for each need

### (a) Company submissions (changed companies)

- **Best documented list for "what changed today"**: the daily index for the day (A1), available from about 10:00 p.m. ET, with corrections handled by the weekly full index.
- **Per-company fetch**: submissions JSON (A5), real time, under one second of processing delay. This is documented as the freshest per-company source.
- **Bulk alternative**: `submissions.zip` (A6), nightly at about 3:00 a.m. ET, full history.
- **Efficiency**: the SEC documents no batch endpoint for many companies, no conditional request support and no compression statement. The only documented bulk route is the nightly zip.
- The RSS feeds (A4) list XBRL filings only, every ten minutes on weekdays; they are not a full filing list.

### (b) Ownership filings (Forms 3, 4, 5 and XML documents)

- **List of what was filed**: the daily index (A1). Forms 3, 4 and 5 have a later cut-off (10:00 p.m. ET) and a next-business-day dissemination rule (documented).
- **Structured content**: the insider transactions data set (see (d) below) is a quarterly flattened XML extract, not a daily list.
- **XML documents**: the per-filing directory and `.txt` path (A2). The XML document names are not documented in the fetched pages; the per-filing index is the documented way to find them (verifying the XML file name requires fetching a filing index, which was not done).

### (c) 13F filings (13F-HR and information tables)

- **List of what was filed**: the daily index (A1), 13F-HR is a form type in it.
- **Structured content**: the Form 13F data set, quarterly, with three-month windows, and it may be refreshed in later quarters (see (d) below). It is not a daily list.
- Information table content from the individual filing: not traced to a documentation page in this session; unverified.

### (d) Quarterly and periodic data sets

Documented quarterly data sets, all from the SEC data-set pages (fetched):

| Data set | Coverage on page | Cadence and lag | File list on page |
|---|---|---|---|
| Form N-PORT | Oct 2019 to Sep 2026 | quarterly; filings after 5:30 p.m. ET on the last business day roll to the next posting | Yes, table of quarterly ZIPs |
| Form N-CEN | Sep 2018 to Sep 2026 | quarterly, about one-quarter lag | Yes, table of ZIPs (also mentions a metadata JSON file not linked) |
| Financial Statement Data Sets | Jan 2009 to Sep 2026 | monthly (corrected by the provider registry) | Yes, table from 2009 Q1 |
| Insider Transactions (Forms 3, 4, 5 XML) | Jan 2006 to Sep 2026 | quarterly | Yes, table of ZIPs |
| Form 13F | Jul 2013 to Aug 2026 | quarterly; since March 2024, three-month windows ending in Feb, May, Aug and Nov | Yes, table of ZIPs |
| Form D | Sep 2009 to Sep 2026 | quarterly | Yes, table from 2026 Q3 back to 2008 Q1 |
| Form ADV (RIA and ERA) | Jun 2006 onward (RIA), per month | monthly | Yes, "Data Downloads" table |

Each of these pages states no access rules, rate limit, identification requirement or licence, and names a contact address (documented). None of the pages documents a daily or change list; each says the data set "will be updated quarterly" (or monthly for ADV), and each includes the disclaimer "we cannot guarantee the accuracy."

- Financial Statement Data Sets: the December 2024 reprocessing (only submissions and primary-statement numeric data, a new `segments` field in the NUM file) is documented (fetched page).
- 13F: refreshes on 2024-01-09 and 2024-03-12 are documented on the 13F page (fetched).
- Insider Transactions: the July 2025 addition of an AFF10B5ONE element to the SUBMISSION file is documented (fetched page).
- Financial Statement and Notes data sets moving to monthly updates after 2020: **unverified** (search snippet only, page not fetched).
- BDC data sets monthly: **unverified** (search snippet only).

### (e) Bulk nightly files and the ticker/exchange file

- `submissions.zip` and `companyfacts.zip`: nightly, about 3:00 a.m. ET (section A6).
- Ticker files: periodic, no cadence (section A7).

## C. Access rules that bound a capture (SEC)

- **Rate limit**: "Current max request rate: 10 requests/second" (documented, Accessing EDGAR Data). Developer Resources: "regardless of the number of machines used" (documented). The SEC "reserves the right to limit request rates" (documented).
- **Enforcement**: a 429 status for an exceeded limit (a search snippet only; the fetched page states none, see the provider registry). The temporary block and 10-minute wait are **unverified** (the snippet is from the 2021 announcement, not fetched).
- **Identification (User-Agent)**: "declare your user agent in request headers" (documented as a request, Accessing EDGAR Data, with a sample of a company name and an admin email). The page does not call it a hard requirement. A 400 response for a missing User-Agent is **unverified** (search snippet only).
- **Crawling**: "The SEC does not allow botnets or automated tools to crawl the site" (documented, Accessing EDGAR Data). Developer Resources: "does not allow 'unclassified' bots or automated tools to crawl the site" (documented).
- **Bulk download**: "Download only what you need" and "moderate requests to minimize server load" (documented). The SEC offers its zip bulk files (section A6) and data sets (section C); it states no preference between them.
- **Support**: "We do not offer technical support for developing or debugging scripted processes" (documented, Accessing EDGAR Data).
- **Licence**: "Anyone can access and download this information for free" (documented, Accessing EDGAR Data).

## D. Other SEC data sets our loads read

### D1. Form ADV and the Investment Adviser Public Disclosure site (`iapd.adv`, `iapd.adv.fund`)

- **Publishes a file list?** Yes for the RIA and ERA monthly reports. The ["Information About Registered Investment Advisers and Exempt Reporting Advisers"](https://www.sec.gov/data-research/sec-markets-data/information-about-registered-investment-advisers-exempt-reporting-advisers) page has a "Data Downloads" table listing each monthly file, its format and its size (documented). Files: ZIP containing a spreadsheet, or a standalone XLSX; some months are PDF "no data" notices. Coverage on the page runs from June 2006 (RIA) to December 2026 (documented).
- **Cadence**: monthly, "Last Reviewed or Updated: Dec. 1, 2026" (documented). No publication day is given.
- **Historical CSV**: the same page links historical Form ADV data from January 2001 in CSV, on a separate page (documented as a link; the CSV page itself was not fetched, so its contents are unverified).
- **Scope**: the report is "a subset of the information that is filed on Form ADV," and Exempt Reporting Advisers file only Items 1, 2, 3, 6, 7, 10 and 11 (documented, the report page). Some country fields are missing from the current report and "will be added back" (documented).
- **Schedule D private fund data**: not on the report page. Whether any file carries Schedule D is **unverified**: the IAPD compilation page (where the XML file and private fund content would be described) returned only its header when fetched.
- **Changes**: January 2019 is marked "unavailable due to federal government shutdown" (documented).
- **Access rules**: none stated; contacts are named for questions and for FOIA requests (documented).
- **Ruling on file list**: publishes a file list (documented). **Best way to learn what changed**: compare the month's table against the last captured month; no change feed is documented.

### D2. Company facts (`sec.company-facts`)

- `companyfacts.zip`: the nightly bulk of all XBRL frame and company-facts data (documented, section A6).
- Companyfacts per CIK: `data.sec.gov/api/xbrl/companyfacts/CIK##########.json` (documented).
- Companyconcept: one concept for one company, with a separate array per unit (documented).
- Frames: "one fact for each reporting entity that is last filed" for a closest matching period, annual, quarterly or instantaneous (documented). Frames are a per-period cross-company list, not a file list.
- Per-CIK update cadence for companyfacts: not stated beyond the nightly recompile of the zip (not documented for the API).
- Conditional requests and compression: not documented.
- **Ruling**: API and nightly zip. **Best way to learn what changed**: the submissions API or the daily index tells which companies filed XBRL; the companyfacts JSON or zip is then re-read. The SEC documents no per-company change timestamp for companyfacts.

### D3. Prospectus and registration filings (`sec.prospectus`, `sec.registration`: 424B4, S-1, F-1)

- The SEC documents no form-specific list for these forms. They appear in the daily and full indexes like any other form type (the indexes are documented to list filings; the form-type filter is the index's form field, documented as the "form" index type on the Accessing EDGAR Data page).
- Daily capture: filter the day's index on the form type. The form-type sort order is **unverified**.
- The SEC's RSS feeds (A4) cover XBRL filings only; 424B4 and S-1 are not in the XBRL-only feeds (inference from the feed descriptions; not stated on the page, so **unverified**).
- **Ruling**: publishes a file list (the daily index). **Best way to learn what changed**: the daily index for the day, filtered by form type.

## E. Other sources

### E1. GLEIF (`gleif`)

- **Golden Copy and delta files** (documented, [Download the Golden Copy and Delta Files](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy)): the full Golden Copy (Level 1, Level 2 RR-CDF and Reporting Exceptions, plus an RDF version) and four delta files, "Eight hours earlier," "24 hours earlier," "Seven days earlier" and "One month (31 days) earlier." GLEIF "issues three sets of Golden Copy Files daily" (documented). No UTC publish times are on this page.
- **Delta labels in the API** (IntraDay, LastDay, LastWeek, LastMonth) and **UTC cut-offs** (00:00, 08:00, 16:00 with files about two hours later): from search snippets of a v2.3 specification whose PDF returned 404. **Unverified.**
- **Publication listing endpoint**: the `goldencopy.gleif.org/api/v2/golden-copies/publishes` path is named in a search snippet, not on the fetched page. Our code reads `https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest`, observed in our own captures on 2026-12-01. That is **not a documentation source**. Status: **unverified** as a documented list; the fetched page documents no file-list endpoint.
- **Ruling**: the Golden Copy page documents the file sets and windows but **no file list** (not documented). The delta windows are the documented way to learn what changed (the delta files contain "only the most recent version" of changed records and flag deletions, the latter from a search snippet, so **unverified**).
- **ISIN-to-LEI relationship files** (documented, [Download ISIN-to-LEI Relationship Files](https://www.gleif.org/en/lei-data/lei-mapping/download-isin-to-lei-relationship-files)): one ZIP per day, listed in a table by date with a "Previous" link; naming `isin-lei-YYYYMMDDTHHMMSS.zip` with a time around 08:15. Scope: "new ISINs issued by early mover national numbering agencies." Ruling: **publishes a file list** (the date table). Best way to learn what changed: the new day's zip. Format: the page links a CSV Import Guide (v1.1), so CSV is likely but not confirmed on the page (**unverified**).
- **Access rules**: "publicly available on the GLEIF website"; the LEI Data Terms of Use are linked but their text was not read (**unverified**). No rate limit is documented on the fetched pages.

### E2. OpenFIGI (`openfigi`)

- **Documented** ([OpenFIGI API Documentation](https://www.openfigi.com/api/documentation)): mapping endpoints `POST /v3/mapping` and `GET /v3/mapping/values/:key`. Rate limits: 25 requests per minute and 10 jobs per request without a key; 250 requests per minute and 100 jobs per request with a key; 15,000 results per job in both tiers. Key header `X-OPENFIGI-APIKEY`.
- **Bulk file or file list**: the page documents no bulk file, dataset download or file list. Ruling: **API only** (documented as the absence of any file list on the docs page).
- **Discrepancy**: the OpenFIGI FAQ, through a search snippet, states a different per-minute figure (25,000 jobs per minute). **Unverified** which is current.
- **Other items from search snippets, unverified**: 429 with a `retry-after` header; `ratelimit-*` response headers; the search/filter API limits (5 and 20 requests per minute, 100 results per page); the v1 and v2 deprecation dates; the "free and open to the public" statement is on the fetched page (documented).
- **Best way to learn what changed**: the API has no change feed documented; a daily capture would re-map the identifiers it holds.

### E3. ISO 10383 market identifier codes (reference list)

- **Documented** ([ISO 20022: Market Identifier Codes](https://www.iso20022.org/market-identifier-codes)): the current list in XLSX, PDF, CSV and XML, with an XSD schema and an annexes PDF.
- **Cadence**: "published on the second Monday of the month," or the next business day if that is a holiday; modifications "become effective on the fourth Monday of the month" (documented).
- **Notifications**: subscription by email form (documented).
- **Archive**: the page lists only upcoming dates and the current files, not past publications (documented). **Ruling: publishes files without a list.** Best way to learn what changed: compare the new XML or CSV against the version held, on the second Monday.
- **Cost**: creation, maintenance and deactivation of MICs "is free of charge" (documented). The ISO 10383 standard text itself is a paid document (search snippet; **unverified**).

### E4. Stock exchange reference list (`sec-cover-exchange`)

- The reference folder `rules/reference/published/sec-cover-exchange` holds a list of cover-page exchange values. The SEC's dei:SecurityExchangeName element "takes values from a fixed list," with acronym values, and the list is defined in the EDGAR Filer Manual and XBRL Guide (search snippets; the XBRL Guide PDF was fetched but its text was not extracted, so **unverified**).
- Whether the SEC publishes a standalone file of exchange codes: **not documented** (not traced on a fetched page).
- Best way to learn what changed: the SEC cover-page element list in each EDGAR Filer Manual release (unverified).

### E5. OECD corporate tax statistics (`corporate-tax-rates` reference folder)

- The OECD Corporate Tax Statistics database page could not be fetched (403). From search snippets: an annual series, the 2026 edition latest, the database page "last updated on 21 July 2026," with an "Access now" link. The file formats and any file list are **unverified**.
- Status: **not documented** on a fetched page. Best way to learn what changed: the annual edition date (unverified). Access rules: unverified.

## Summary by source category

Categories: "publishes a file list", "publishes files without a list", "API only", "not documented".

| Source | Category | Best way to learn what changed | Latency |
|---|---|---|---|
| SEC daily index | publishes a file list | the day's index, append-only, corrected by the weekly full index | nightly from about 10 p.m. ET |
| SEC full index | publishes a file list | rebuilt weekly for corrections | Saturday morning |
| SEC submissions API | API only (plus nightly zip) | per company, poll the JSON | under one second processing delay (documented) |
| SEC submissions.zip, companyfacts.zip | publishes files without a list | nightly full re-download | about 3:00 a.m. ET |
| SEC structured RSS | publishes a feed | XBRL filings only | every ten minutes, weekdays |
| SEC quarterly data sets | publishes a file list | quarterly table, one new zip per quarter | about one quarter lag |
| SEC Form ADV monthly reports | publishes a file list | monthly table | monthly |
| SEC ticker files | publishes files without a list | re-read the file | periodic, undocumented |
| GLEIF Golden Copy | not documented (no list on the page) | the four delta windows | three sets daily (documented) |
| GLEIF ISIN-to-LEI | publishes a file list | the day's zip | daily |
| OpenFIGI | API only | re-map held identifiers | not applicable |
| ISO 10383 MIC | publishes files without a list | compare on the second Monday | monthly |
| SEC cover-page exchange list | not documented | the Filer Manual release | unverified |
| OECD tax statistics | not documented | annual edition | unverified |

## F. Recommendation table

| Source | Best official list | How a daily capture uses it | What the SEC does not document |
|---|---|---|---|
| Company submissions | Daily index (A1), nightly from about 10 p.m. ET; submissions JSON per company (A5), real time | Read the day's form index; for each changed company, fetch its submissions JSON; reconcile with the weekly full index | conditional requests (ETag, If-Modified-Since); compression; a batch endpoint for many companies |
| Ownership (Forms 3, 4, 5) | Daily index, filtered to 3, 4, 5 (cut-off 10 p.m. ET) | Same as above; use the insider transactions data set only for quarterly reconciliation | a daily XML-level feed; the XML file names inside a filing (the per-filing index is the route) |
| 13F | Daily index, filtered to 13F-HR; 13F data set quarterly | Daily index for new filings; the quarterly set for the structured extract | the information-table file names in a filing (not traced) |
| N-PORT and N-CEN | Quarterly data sets (table of ZIPs) | Quarterly download; the daily index is the only daily list (form types not traced to a page) | any daily change list for these forms |
| Financial Statement Data Sets | Quarterly table | Quarterly reconciliation only | daily refresh |
| Form ADV | Monthly Data Downloads table | Monthly download; compare the month's file | Schedule D content (unverified); a change feed |
| Company facts | companyfacts.zip nightly; companyfacts and frames APIs | Re-read the companyfacts JSON for companies that filed XBRL the day before | per-company change timestamp; conditional requests |
| Ticker file | company_tickers.json (periodic, no time) | Re-read on a schedule and diff | a cadence or a change list |
| GLEIF | Golden Copy delta files (8 h, 24 h, 7 d, 1 month); ISIN-to-LEI daily zip list | Use the 24-hour delta for daily changes; the publication list endpoint is unverified | a documented publication list; the UTC publish times (unverified) |
| OpenFIGI | API only | Re-map held identifiers in batches within the rate limit | any file list or bulk download |
| ISO 10383 MIC | Current file set, second Monday monthly | Compare the new file on the second Monday | a past-publication archive |

## What we could not determine

- Whether the SEC publishes a **Latest Filings** RSS or Atom feed, and its per-form feeds. Not traced to a fetched page.
- Whether the SEC documents **conditional requests or compression** for any endpoint. Not stated on the pages fetched.
- The **User-Agent** as a hard requirement and the 400 response for a missing one. The SEC page asks users to declare one.
- The **Schedule D** content of the Form ADV files and the content of the IAPD compilation page (its fetch returned only a header).
- The **form-type sort order** of the SEC daily and full index files.
- The **Financial Statement and Notes** and **BDC** cadence (monthly, from a search snippet).
- The GLEIF **publication list endpoint**, the **delta type names**, the **UTC publish times** and the **deletion flag** in delta files (all from snippets of a v2.3 specification whose PDF returned 404).
- The **SEC cover-page exchange code list** as a published file.
- The **OECD** file formats and update rule (page returned 403).
- **ISO 10383** standard text licence (paid standard, not read).
- **OpenFIGI** FAQ rate figures and deprecation dates (snippets only).

## Checks a person would run

These were not run.

1. Read the header of a day's daily index (`https://www.sec.gov/Archives/edgar/daily-index/<yyyy>/QTR<q>/` then the form file) to confirm the sort order, and check the `Last-Modified` and `ETag` response headers on one daily index file and one submissions JSON to see whether conditional requests are honored.
2. Compare the `Content-Encoding` response header on a `data.sec.gov/submissions` request sent with `Accept-Encoding: gzip`.
3. Open the SEC Latest Filings page (`https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent`) in a browser and note whether it offers an Atom or RSS link, and the format.
4. Open `https://adviserinfo.sec.gov/compilation` in a browser and list the file names and their coverage, to settle the Schedule D question.
5. Open `https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy` and the API page in a browser to read the publication list endpoint and the delta type names.
6. Open `https://www.openfigi.com/about/faq` and compare the per-minute figure with the documentation page.
7. Open `https://www.oecd.org/tax/beps/corporate-tax-statistics-database.htm` in a browser (the fetch returned 403) and list the file formats.
8. Open the EDGAR XBRL Guide PDF in a PDF reader and search for `SecurityExchangeName` to find the value list.
