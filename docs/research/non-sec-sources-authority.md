# Authority for the Non-SEC Sources We Load

Date: 2026-12-01
Scope: for each non-SEC data source and reference set we load, the provider's own page that states what it publishes, how to learn what changed, its cadence and its access rules. Covers GLEIF (Golden Copy and ISIN-to-LEI), OpenFIGI (API, and the composite and country codes), ISO 10383 MIC, the OECD corporate tax statistics, the Inforeach exchange mapping, and the origin of the reference sets and captures we hold. Documentation pages only: no data file, API response or index was fetched. The SEC lists are covered in the SEC file-list note.

## Method and fetch log

- Page fetches: 17 (WebFetch). Searches: 7 (WebSearch, used only to find official URLs; no claim below rests on a search snippet without being marked unverified).
- Fetched and read (documentation pages):
  1. [GLEIF Golden Copy overview](https://www.gleif.org/en/lei-data/gleif-golden-copy)
  2. [GLEIF Download the Golden Copy and Delta Files](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy)
  3. [GLEIF LEI Data Terms of Use](https://www.gleif.org/en/meta/lei-data-terms-of-use)
  4. [GLEIF API page](https://www.gleif.org/en/lei-data/gleif-api)
  5. [GLEIF Download ISIN-to-LEI Relationship Files](https://www.gleif.org/en/lei-data/lei-mapping/download-isin-to-lei-relationship-files)
  6. [OpenFIGI API Documentation](https://www.openfigi.com/api/documentation)
  7. [OpenFIGI FAQ](https://www.openfigi.com/about/faq)
  8. [OpenFIGI Exchange Codes](https://www.openfigi.com/about/exchange-codes)
  9. [ISO 20022: Market Identifier Codes](https://www.iso20022.org/market-identifier-codes)
  10. [InfoReach: Bloomberg Exchange Code Mapping](https://www.inforeachinc.com/bloomberg-exchange-code-mapping)
  11. [InfoReach Terms of Use](https://www.inforeachinc.com/terms-of-use)
  12. [GLEIF Supporting Documents](https://www.gleif.org/en/lei-data/access-and-use-lei-data/supporting-documents)
  13. [GLEIF blog, "Getting Technical #1" (Golden Copy file download API, dated 2022)](https://www.gleif.org/en/newsroom/blog/getting-technical-number1-it-updates-across-the-global-lei-system-golden-copy-file-download-api)
- Returned no readable text:
  - GLEIF Golden Copy and Delta Files specification v2.3 at `https://www.gleif.org/media/pages/lei-data/gleif-golden-copy/...v2.3_final.pdf`: HTTP 404. Not retried.
  - GLEIF Golden Copy and Delta Files specification v2.3 at `https://www.gleif.org/lei-data/gleif-golden-copy/2026-11-03_gleif-golden-copy-and-delta-files_v2.3_final.pdf` (the path named on the GLEIF overview page): the PDF was returned as binary. Its text is in compressed, glyph-encoded fonts; WebFetch could not read it, and a local text extraction of the saved bytes produced no readable text.
  - GLEIF technical notification on Golden Copy API download endpoints (PDF, 2022): the same glyph-encoded problem.
- Stopped: `oecd.org` returned HTTP 403 on the dataset page (`https://www.oecd.org/en/data/datasets/corporate-income-tax-rates-database.html`). Per the host rule, no further oecd.org page was requested. The earlier 403 on the OECD tax-statistics page was not retried.
- No data file, API response, `goldencopy.gleif.org/api` call or capture file was requested or read. The Inforeach capture folder was read only for its page title, canonical link and file-link names. The .xlsx file in it was not opened.

## 1. GLEIF: Golden Copy (`gleif`) and ISIN-to-LEI (`gleif-isin-lei`)

**Authoritative pages.** The GLEIF Golden Copy overview and download pages (fetched, items 1 and 2). The GLEIF Golden Copy and Delta Files specification (v2.3, named on the overview page) could not be read (see the fetch log). The GLEIF API page (item 4) documents the LEI API and not the Golden Copy list.

**What is published.**
- Golden Copy full files in XML, JSON and CSV: Level 1 (LEI records), Level 2 (relationships, RR-CDF) and Reporting Exceptions, plus an RDF version (download page, fetched).
- Four delta files published with each Golden Copy version, covering LEIs newly issued or revised relative to versions published 8 hours, 24 hours, 7 days and one month (31 days) earlier (overview and download pages, fetched). The delta files "identify only newly issued LEIs and / or revisions to an LEI's reference data" (download page, fetched).
- The 2022 blog post shows the delta parameter as `?delta=IntraDay` on a test URL (fetched; it describes an upcoming change, so current behaviour may differ).

**Cadence and times.** "Three sets of updated Golden Copy Files daily (02:00 UTC, 10:00 UTC, 18:00 UTC)" (overview page, fetched). The 2022 blog says "three times per day" without times. Delta files are published with each Golden Copy version; the pages give no separate schedule for them.

**How to learn what changed.** The delta window that matches the gap since the last load (the 8-hour, 24-hour, 7-day or 31-day file). Whether a delta file flags a deletion is not stated on any fetched GLEIF page. The repo states that GLEIF flags deletions in delta files only (`sources/gleif/level1-fields.yaml`, line 24); that is our reading, not a GLEIF statement.

**Publication list endpoint.** Not stated on any fetched page. Search snippets (unverified) name `https://goldencopy.gleif.org/api/v2/golden-copies/publishes`, with `/latest` for the newest files, and delta names `IntraDay`, `LastDay`, `LastWeek`, `LastMonth` as the `delta` values. Our capture script reads `https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest` (`scripts/ops/gleif_daily_capture.py`, line 32). That is our code's use of an endpoint whose documentation we could not read.

**ISIN-to-LEI files (`gleif-isin-lei`).**
- One ZIP per day, named `isin-lei-<timestamp>.zip`, with the timestamp in the name. The page lists the files by date with a "Previous" link to older pages (fetched).
- Coverage: new ISINs issued by "early mover national numbering agencies"; the page says 116 national numbering agencies issue ISINs in total (fetched).
- The page links a "CSV Import Guide (Version 1.1)" but does not state the contents' format in words. The page does not state a publication time; the time appears only in the file name.

**Access and licence.**
- LEI data is "provided under the CC0 licence" (LEI Data Terms of Use, fetched). Access is free through the Access Service.
- Users must not claim rights in the LEIs, must not circumvent technical restrictions, must not imply GLEIF endorses their use, and must not use the GLEIF trademark without asking. GLEIF may suspend the Access Service. The terms set a liquidated-damages amount of CHF 100,000 per case of non-compliance. Governing law is Swiss, with the courts of Basel (all fetched).
- No rate limit is stated on any fetched page.
- The ISIN-to-LEI page states no licence of its own; its footer links the LEI terms (fetched). Whether the ISIN files carry the CC0 grant is not stated.

## 2. OpenFIGI (`openfigi`) and the composite and country codes (`openfigi-country-composite`)

**Authoritative pages.** The API documentation (fetched, item 6) and the FAQ (fetched, item 7). The API documentation is the authority for limits and endpoints.

**What is published.** API only. Mapping endpoints `POST /v3/mapping` and `GET /v3/mapping/values/:key`; search and filter endpoints `POST /v3/search` and `POST /v3/filter`; an OpenAPI schema at `GET /schema`. The documentation and the FAQ state no bulk file. The FAQ says "Bulk flat files are not available on the site" and that the Search page exports up to 5,000 results as CSV (fetched).

**Rate limits (documentation, fetched).**

| Endpoint | Without a key | With a key |
|---|---|---|
| Mapping (`/v3/mapping`, `/v3/mapping/values/:key`) | 25 requests per minute; 10 jobs per request | 250 requests per minute; 100 jobs per request |
| Search and filter (`/v3/search`, `/v3/filter`) | 5 requests per minute | 20 requests per minute |

- Both tiers: 15,000 results per job; 100 results per page and 150 pages on search; 12 terms per search query.
- Limits apply per API key, or per IP address when no key is sent. Each 60-second window starts with the first request in it.
- Key header: `X-OPENFIGI-APIKEY`.
- Too many mapping jobs in one request returns HTTP 413, not 429.

**Response headers and retry (documentation, fetched).** `ratelimit-policy`, `ratelimit-limit`, `ratelimit-remaining`, `ratelimit-reset` and `retry-after`. `retry-after` is sent only with a 429 response and gives the seconds to wait. The docs say to wait that long before sending more requests. The status table gives exponential backoff for 500 and 503 errors, not for 429.

**FAQ conflict.** The FAQ describes "a rate limit of 25,000 jobs per minute" for the free web-based mapping API, with no key mentioned (fetched). The documentation gives 25 requests per minute without a key, and 10 jobs per request, so 25,000 jobs per minute cannot be a limit on the same calls under the documentation's numbers. Which figure the service enforces is unverified. The documentation is the technical statement and is used for our limits.

**Versions and deprecation.** The documentation documents only `/v3/` and states no deprecation dates or version history (fetched). The FAQ states none (fetched). Statements that v1 and v2 are deprecated, with dates, came from search snippets only and are unverified.

**Licence.** The FAQ says the FIGI symbology is "provided free of charge to all" with "no licensing or re-use restrictions," and that the standard incorporates the MIT open source licence. It says the API cannot return third-party proprietary identifiers because of licensing and redistribution limits (fetched). The FAQ gives no separate terms for downloads.

**Composite and country codes (where OpenFIGI documents them).**
- The [Exchange Codes page](https://www.openfigi.com/about/exchange-codes) (fetched) lists 498 equity exchange codes. Each row has the exchange code, the exchange name, a composite code and composite name, a "True Composite" Yes or No column, and an "ISO Country Code" two-letter column. The page is also offered as a CSV download.
- The page defines no term "composite" or "True Composite" in prose; the meaning of the flag is unverified. The page does not name the ISO standard behind its country column (the column header says "ISO"). The page states no source or licence for the list.
- The API documentation defines `exchCode` and `micCode` as request fields, with valid values from `GET /v3/mapping/values/exchCode` and `micCode`. It defines `compositeFIGI` only through the `idType` table ("COMPOSITE_ID_BB_GLOBAL ... linking FIGIs at the trading venue level within the same country or market") (fetched). It states no country field.
- Our table `openfigi-country-composite` holds 11 countries (see section 6). It is our selection of OpenFIGI's composite codes, measured on our captured OpenFIGI answers (`arks/finance/skills/security-master/SKILL.md`, line 395). It is not copied from the Exchange Codes page.

**How to learn what changed.** No change feed is documented. Re-run the mappings for held identifiers and compare; for the exchange-code table, re-download the page's CSV and diff it (a check a person would run, not run here).

## 3. ISO 10383 market identifier codes (`iso-10383-mic`)

**Authoritative page.** [ISO 20022: Market Identifier Codes](https://www.iso20022.org/market-identifier-codes) (fetched, item 9). The registration authority is ISO 10383 RA; the page names no operator. Search snippets name SWIFT as operator (unverified).

**What is published.** The current list as `ISO10383_MIC.xlsx`, `.pdf`, `.csv` and `.xml`, with the schema `ISO10383_MIC.xsd`. An annex PDF per release (`ISO10383_MIC_Annexes_<month><year>.pdf`); the page does not say what the annex lists, though search snippets say it lists new, updated and expired MICs (unverified).

**Cadence.** The list is published on the second Monday of each month, or the next business day if that is a holiday (the page gives both the registration authority's country and Belgium as the holiday reference). Modifications take effect on the fourth Monday of the month. Requests validated by the first Monday are included; later valid requests are included on a best-effort basis (fetched).

**How to learn what changed.** Compare the new file against the version held on the publication Monday. The page offers an email subscription for each new list (fetched). The page states no change list and no archive of past publications (fetched); the annex PDF is the only change description, and its content is not read here.

**Access and cost.** "The creation, maintenance and deactivation of Market Identifier Codes (MIC) is free of charge" (fetched). The page links a "Terms of use" PDF and states no licence in its text; the PDF was not fetched (unverified). Whether downloading the list is free is not stated.

## 4. OECD corporate tax statistics (`oecd.corporate-tax-statistics`, reference set `corporate-tax-rates`)

**Authoritative pages.** The OECD dataset page (`https://www.oecd.org/en/data/datasets/corporate-income-tax-rates-database.html`) returned 403 and was not read. The OECD tax-statistics page returned 403 in an earlier session and was not retried. Every OECD fact below comes from search snippets and is unverified.

**What is published (snippets, unverified).** The Corporate Income Tax Rates Database, the dataflow `OECD.CTP.TPS:DSD_TAX_CIT@DF_CIT` version 2.0 on OECD Data Explorer, with combined central and sub-central statutory rates by country. The Corporate Tax Statistics publication is a yearly report (editions in 2020, 2021, 2022, 2023, 2024, 2025 and 2026). Our repo states the same dataflow (`arks/finance/skills/company-financials/SKILL.md`, line 286).

**Cadence (snippets, unverified).** The database page "last updated on 21 July 2026"; the 2026 edition is dated 21 July 2026; the Data Explorer dataflow is dated June 2026. No fixed annual release date was found.

**Terms (snippets, unverified).** The OECD Terms and Conditions are linked at `https://www.oecd.org/en/about/terms-conditions.html` (named in a 2026 FAQ snippet). The 2023 report says use of the work "is governed by the Terms and Conditions" at `https://www.oecd.org/termsandconditions`. The licence named in those terms was not read.

**Formats.** Not determined. The Data Explorer offers a query interface; which download formats it offers for this dataflow was not read.

**How to learn what changed.** The database page's "last updated" date and the Data Explorer dataflow's update date, both to be read in a browser (a check a person would run). No change feed is known.

## 5. Inforeach exchange mapping (`inforeach-exchanges`)

**Provider identified.** InfoReach, Inc., at inforeachinc.com. The capture's own `page.html` has the title "Bloomberg Exchange Code Mapping" and canonical link `https://www.inforeachinc.com/bloomberg-exchange-code-mapping`, and its one file link is an .xlsx on the same site. The provider's page (fetched, item 10) says the mapping uses Bloomberg exchange codes beside ISO Market Identifier Codes. It does not name who compiled the mapping or who owns the codes. The title names Bloomberg as the code system; the owner is unverified.

**What is published.** One Excel download, "Download Mapping as Excel" (fetched). The page presents equity, non-equity and equity derivatives exchanges with the columns Bloomberg exchange code, name, composite, MIC, operating MIC and country. We did not open the file.

**Cadence and version.** Not stated. The page gives no update frequency, no last-updated date and no version note (fetched). The footer's copyright year refers to the website.

**Terms (fetched, item 11).** Terms "last updated and became effective on August 30, 2018." Site content is "owned by or licensed to InfoReach or other authorized third parties." Downloadable material is licensed on a "limited, revocable, worldwide, royalty-free right" to use and reproduce "solely for your own internal business purposes." Commercial exploitation, resale and redistribution are barred without written agreement. The terms say any licence that comes with specific materials overrides them. They do not mention third-party data such as exchange codes.

**Repo use.** No file in `sources/`, `rules/`, `docs/`, `skills/`, `scripts/` or `edgar_warehouse/` names Inforeach or this mapping. The MIC crosswalk for OpenFIGI uses `iso-10383-mic`, not this file (`sources/openfigi/source.yaml`, lines 200-206). Our use of the Inforeach file is therefore not recorded in the repo.

**How to learn what changed.** The page gives no change notice. Compare the downloaded file with the held copy at each use.

## 6. Origin of the reference sets and captures

Each entry cites the repo file that records the origin. "Origin not recorded" means no repo file says where the list came from.

| Set or capture | Origin | Classification | Repo file that says so |
|---|---|---|---|
| `iso-4217-currencies` (v1) | The ISO 4217 current list (list one, published 2026-09-17): 178 currency and fund codes with names, numeric codes and minor units | Outside (ISO 4217's maintenance agency) | `rules/reference/published/iso-4217-currencies/1`, `scripts/dev/reload_rdm.py` |
| `iso-3166-countries` (v1) | The UN Statistics Division's M49 overview page: ISO alpha-2 country codes under their sub-region and region; each country crosswalked to the currencies the ISO 4217 list names | Outside (UN Statistics Division); Taiwan added and marked | `rules/reference/published/iso-3166-countries/1`, `scripts/dev/reload_rdm.py` |
| `financial-line-items` (v1) | Our standard line-item map, built on research notes; its concept keys come from the us-gaap and ifrs-full XBRL taxonomies | Internal (ours), no provider for the list | `arks/finance/skills/company-financials/SKILL.md`, line 285 ("internal"); `sources/sec.company-facts/line-items.yaml`, header |
| `company-catalog-dictionary` (capture folder `company-catalog-dictionary-20261005`, holds `company_tickers.json` and a manifest) | Origin not recorded for the folder. The closest repo evidence is that our SEC capture fetches the SEC's ticker file, `https://www.sec.gov/files/company_tickers_exchange.json` (`scripts/ops/sec_daily_capture.py`, line 42). The folder's name and file name are not tied to that line in the repo. | Origin not recorded (likely SEC; unverified) | none |
| `company-pagination` (capture folder `company-pagination-s3-20261004`, holds continuation pages named by hash) | SEC: continuation pages of the SEC submissions JSON (`https://data.sec.gov/submissions/`). The "s3" in the folder name is not explained in the repo. | Outside: SEC | `sources/sec.company/source.yaml`, lines 37-38 (URL prefix) and line 66 (provider SEC); `sources/sec.company/pagination.yaml`, header |
| `mdm-kinds` (v1) | Our RDM code set of the master kinds; each code's definition is in the set | Internal (ours), no provider | `skills/data-onboarding/REFERENCE.md`, lines 252-253; `skills/data-profiling/SKILL.md`, line 361 |
| `mdm-relationship-types` (v7 pinned) | Our RDM code set of relationship types; each type is a code with its rules | Internal (ours), no provider | `skills/data-onboarding/REFERENCE.md`, lines 185-192; `rules/merge/reference-pins.yaml`, lines 11-12 |

Other sets in the same folder, for reference: `corporate-tax-rates` is OECD (`arks/finance/skills/company-financials/SKILL.md`, line 286); `openfigi-country-composite` and `iso-10383-mic` are section 2 and section 3 above.

## Still unverified

- GLEIF Golden Copy delta names (`IntraDay`, `LastDay`, `LastWeek`, `LastMonth`) and the delta retention period: search snippets of the v2.3 specification only.
- GLEIF publication list endpoint, its response and its pagination: search snippets only. The repo's use of `/publishes/latest` is not confirmed against a documentation page.
- Whether GLEIF delta files flag deletions and how: no fetched GLEIF page states it. The repo's statement (`sources/gleif/level1-fields.yaml`, line 24) is not confirmed against a provider page.
- GLEIF UTC cut-offs for the Golden Copy (about two hours after 02:00, 10:00 and 18:00 UTC): the times are on the overview page; the cut-off rule is from a snippet of the v2.3 specification.
- Whether the ISIN-to-LEI files carry the CC0 grant; the content format of those files.
- OpenFIGI: which rate figure is enforced (documentation 25 requests per minute, or the FAQ's 25,000 jobs per minute); whether v1 and v2 are deprecated, and when; the meaning of "True Composite" on the Exchange Codes page; the standard behind its "ISO" country column; the licence of the Exchange Codes CSV.
- ISO 10383: the terms-of-use PDF's text (linked from the list page, not fetched); the content of the annex PDF; the registration authority's operator (SWIFT, from a snippet); whether downloading the list is free.
- OECD: the file formats, the update rule (annual, no fixed date found), the licence (the OECD Terms and Conditions are named but not read), and the dataflow's current version. All of this comes from snippets, since the OECD host returned 403.
- Inforeach: the cadence, the code owner (the title names Bloomberg; not confirmed on the provider page), and the licence of the Excel file itself beyond the site terms.
- Origin of `company-catalog-dictionary` and of the `s3` copy of `company-pagination`: not recorded in the repo.

## Checks a person would run

These were not run.

1. Open the GLEIF v2.3 specification in a browser (`https://www.gleif.org/lei-data/gleif-golden-copy/2026-11-03_gleif-golden-copy-and-delta-files_v2.3_final.pdf`) and read the delta names, the cut-off times, the publication list endpoint, the deletion rule and the licence.
2. Open the OECD dataset page and the terms page in a browser, read the download formats and the update statement, and record the dataflow version.
3. Open the ISO terms-of-use PDF linked from the MIC page and read the licence.
4. Open the OpenFIGI FAQ and API documentation side by side and check the response headers on a keyed mapping request (a single request to our own key, at the operator's direction).
5. Open the InfoReach Excel file's sheet notes (if any) in a spreadsheet application, without sharing its rows.

## Registry rows

| Source (repo name) | Provider | Authoritative page(s) | Publishes | Learn what changed | Cadence | Access rules | Our capture | Still unverified |
|---|---|---|---|---|---|---|---|---|
| gleif (Golden Copy, full files and delta files) | GLEIF (Global Legal Entity Identifier Foundation) | https://www.gleif.org/en/lei-data/gleif-golden-copy ; https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy ; spec v2.3 linked from the overview (not readable) | Full Golden Copy (Level 1 LEI records, Level 2 relationships, reporting exceptions) in XML, JSON, CSV and RDF; four delta files for changes over 8 hours, 24 hours, 7 days and 31 days | The delta file matching the gap since the last load; deletions not stated on fetched pages | three sets daily at 02:00, 10:00 and 18:00 UTC | Free via the Access Service; LEI Data Terms of Use: CC0 1.0; no circumvention of technical restrictions, no implied endorsement, trademark needs permission; no rate limit stated | sources/gleif, full Level 1 Golden Copy, reads the publication listing `publishes/latest` on goldencopy.gleif.org (scripts/ops/gleif_daily_capture.py) | Delta names and parameter values; publication list endpoint and response; deletion flag in delta files (repo states it, sources/gleif/level1-fields.yaml line 24); cut-off rule; retention of delta files |
| gleif-isin-lei (ISIN-to-LEI relationship files) | GLEIF | https://www.gleif.org/en/lei-data/lei-mapping/download-isin-to-lei-relationship-files | One zip per day of ISIN-to-LEI links for ISINs issued by early mover national numbering agencies, named isin-lei-timestamp.zip; past files in a dated table | The day's new zip; the dated table lists earlier files | daily | Footer links LEI Data Terms of Use; no licence stated on the page; no rate limit stated | capture folder gleif-isin-lei (name only seen) | Licence of the ISIN files; content format (CSV Import Guide v1.1 linked, format not stated); publication time (only in file names) |
| openfigi (mapping and search API) | OpenFIGI | https://www.openfigi.com/api/documentation ; https://www.openfigi.com/about/faq | API only: mapping, search and filter endpoints; OpenAPI schema at /schema; no bulk file | Re-map held identifiers and compare; no change feed documented | on request; API live | Free; key in X-OPENFIGI-APIKEY. Mapping: 25 requests per minute and 10 jobs per request without a key, 250 and 100 with a key. Search: 5 and 20 requests per minute. Per key or per IP; 429 with retry-after; FAQ says FIGI symbology free with no re-use restriction | sources/openfigi, mapping requests to api.openfigi.com/v3 | Which rate figure is enforced (docs vs FAQ 25,000 jobs per minute); v1 and v2 deprecation; FAQ MIT statement scope |
| openfigi-country-composite (reference set, 11 countries) | OpenFIGI (exchange codes); selection and table compiled by us | https://www.openfigi.com/about/exchange-codes (498 exchange codes, composite code, True Composite flag, ISO country code column) | Our table of each country's composite exchange code, from our measured OpenFIGI answers | Re-measure the OpenFIGI answers for the countries; diff the page's CSV download | cadence not stated | Exchange Codes page states no licence for its list; FIGI symbology free per FAQ | rules/reference/published/openfigi-country-composite/1 | Meaning of True Composite; the standard behind the ISO country column; licence of the CSV; cadence of the list |
| iso-10383-mic (reference set) | ISO 10383 Registration Authority (operator per a snippet: SWIFT, unverified) | https://www.iso20022.org/market-identifier-codes | ISO10383_MIC in XLSX, PDF, CSV and XML, with XSD schema; an annex PDF per release | Compare the new file with the held version on the publication Monday; annex PDF per release (content not read); email subscription | monthly: second Monday (next business day if a holiday); changes effective fourth Monday | Creation and maintenance free of charge; a terms-of-use PDF is linked and not read; no past-publication archive on the page | rules/reference/published/iso-10383-mic/1; capture folder iso10383 (name only seen) | Terms-of-use text; annex content; operator; whether download is free |
| oecd.corporate-tax-statistics (OECD Corporate Income Tax Rates Database) | OECD | https://www.oecd.org/en/data/datasets/corporate-income-tax-rates-database.html (403, not read); https://www.oecd.org/en/about/terms-conditions.html (named in a snippet, not read) | Statutory combined central and sub-central corporate income tax rates by country, dataflow OECD.CTP.TPS:DSD_TAX_CIT@DF_CIT version 2.0; yearly Corporate Tax Statistics report | The database page's last-updated date and the dataflow's update date, read in a browser | yearly edition; database updated on release, no fixed date found | OECD Terms and Conditions (named, not read); data limitations disclaimer on the database page (not read) | capture folder oecd.corporate-tax-statistics (name only seen) | Download formats; update rule; licence text; dataflow version currently loaded; all facts from snippets (OECD host returned 403) |
| corporate-tax-rates (reference set, from the OECD database) | OECD | As for oecd.corporate-tax-statistics | Our reference table of each country's statutory rate (the skill's table lists it with a count of 133, not defined there; arks/finance/skills/company-financials/SKILL.md line 286) | As for oecd.corporate-tax-statistics | yearly edition | As for oecd.corporate-tax-statistics | rules/reference/published/corporate-tax-rates/1 | As for oecd.corporate-tax-statistics; the rate year the table holds |
| inforeach-exchanges (Bloomberg Exchange Code Mapping, Excel) | InfoReach, Inc. (code system named as Bloomberg on the page; owner not confirmed) | https://www.inforeachinc.com/bloomberg-exchange-code-mapping ; https://www.inforeachinc.com/terms-of-use | One Excel file mapping Bloomberg exchange codes to name, composite, MIC, operating MIC and country | Compare the downloaded file with the held copy at each use; no change notice on the page | not stated | Terms: internal business use only; no resale, commercial exploitation or redistribution without written agreement; third-party material not licensed openly | capture folder inforeach-exchanges (page.html and one .xlsx; the file not opened) | Cadence; code owner; licence of the Excel file itself; no repo file names this source |
