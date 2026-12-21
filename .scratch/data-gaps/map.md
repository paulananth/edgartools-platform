# Data gaps

Found by asking AutoOntology questions made from the rules and checking each answer on the hosted store (2026-12-20), with the data-gap-audit skill. Ticket 01 is the root cause; the rest are what it let through.
13F holdings and the delivery check of one load are [source-parity 43](../source-parity/issues/43-a-load-names-the-deliveries-it-cannot-find.md); 13F history and its daily holdings capture are [25](../source-parity/issues/25-sec-thirteenf-filing-history.md) and [26](../source-parity/issues/26-capture-13f-information-tables.md).

## Looked at, and not a gap

- N-CEN columns nothing fills: the source's own file leaves them empty (2026 second quarter, 2,335 funds).
- N-CEN details a fund has only when it does the thing (a debt default, a rights offering, securities lending).
- `changed_partition`: a work list, empty when a build is done.
- Links whose misses are within the share the rules declare.

## Checklist for the audit and its skill

- [x] The question generator and the skill, proved live: it finds each gap found by hand, and the GLEIF one no hand question had (2026-12-20 14:50 ET)
- [x] Each gap the rules do not allow put to AutoOntology: 58 questions, 56 gave the store's own count; two read "set aside" as the withheld list, and the question now names the table (2026-12-20 14:50 ET)
- [x] Three-axis review on risky-reviewer (connections, over 300 lines): Standards (hand-offs on both sides, the store's own schemas in place of a three-part mirror name, shares compared as exact decimals), Spec (a kind and the question on every ticket, one cause a ticket, five whys evidenced, 25 and 26 linked), GoF (leave it; one dense line split); all acted on (2026-12-20 14:50 ET)
- [x] The 12 Tessl findings on the merged audit PR weighed: each fixed in a follow-up PR or answered on its thread (4 marked should fix: agreement on numerals alone, joins dropped by catalog filtering, link counts that ignore the given schema, an absent-master count that includes ambiguous masters): 8 fixed (a refused join probe, a place that cannot be listed and an answer that is no JSON each stay with their own finding; trend and recency are questions, not gaps) and 4 answered on their threads (MySQL rendering, the SQL kept in the private report, empty columns not asked, the skill route) (2026-12-20 20:30 ET)
- [x] The 4 should-fix Tessl findings fixed: an answer agrees only by the rows missing or their share, never the complement or a digit in a name; a declared join no one column bears out is a `not measured` finding with why; silver dates and links read in the schema given; the absent-master question counts a value more than one master holds. Failed first on the old script: the agreement cases (`True is False`), `joined` missing, the date count read in `silver` (`IndexError`), the question (`'more than one' in ...`). Review (`reviewer`) found a count ending a sentence not read (`False is True`) and a join probe the store refuses stopping the audit (Tessl's minor finding at line 237): it is a `not measured` finding with why; 34 pass (2026-12-20 16:54 ET)
- [x] Tessl on #2891 fixed: a number is a whole token, so `ward-3` or an exponent's `1e-03` is no count; a link is counted in the schema given, quoted as SQLAlchemy reads it (`Staged-2` reached); the skill says agreement checks numbers, not meaning. Failed first: the two tokens (`True is False`), the quoted names, and the link count (`syntax error near "-"`); 37 pass (2026-12-20 19:47 ET)
- [x] Learning → skill: data-gap-audit (new) (2026-12-20 14:50 ET)
