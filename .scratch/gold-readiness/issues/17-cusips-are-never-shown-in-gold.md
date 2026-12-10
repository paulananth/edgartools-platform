# CUSIPs are never shown in Gold

Status: resolved
Priority: P1
Type: bug
Blocked by: none

## Problem

The operator's rule: a CUSIP is stored but never shown (operator, 2026-12-10: "cusip can be stored but can't be
exposed"). Read on the hosted Gold as the Gold reader, counts only, 2026-12-10:

- `FACT_MASTER_BINDING.SOURCE_KEY` showed each Security record's source key: 383,606 N-PORT, 383,600 OpenFIGI and
  7,311 13F keys pass the CUSIP check digit (the 152 N-CEN adviser hits are all digits: CRD numbers).
- `FACT_NCEN_UNIT_TRUST_HELD_SECURITY.CUSIP` and `FACT_NCEN_UNIT_TRUST_DIVESTMENT.CUSIP` showed 6 each: their specs
  marked the column `sensitivity: none`.
- Masked already: `DIM_SECURITY.CUSIP`, `FACT_THIRTEENF_HOLDING.CUSIP`, `FACT_NPORT_HOLDING.SECURITY_SOURCE_KEY`.

## Decision

- **Every Security source's key is masked** (operator, 2026-12-10: "Every Security source's key (Recommended)"): a
  binding's source key on a row whose master is a Security, whatever the key (a CUSIP, or an ISIN that embeds one).

## Parts

- [x] Gold masks a row's source key where its kind is a Security (`masked_source_keys`), an identifier's value where its
  namespace is masked (`masked_identifier_values`, a Set Aside CUSIP), and either where the kind or namespace is empty; the
  two N-CEN unit trust specs mark `cusip` personal. Tests: the binding fact shows the mask for a Security's key and a
  Company's key as it is (failed first: `assert {'AAA111', 'BBB222'} == {'*********'}`); every fact over a silver table
  holding a CUSIP shows the mask for one landed there (failed first on the two N-CEN facts); a Set Aside CUSIP and a
  binding with no kind show the mask; Gold tests 48 (2026-12-10 14:08 ET)
- [x] The changed specs registered as the deployer (`deploy-silver.sh`), and Gold rebuilt as the deployer
  (`snowflake_deploy.py gold`), counts said first: 116 views and 77 tests (193 nodes), "gold succeeded from 84b4eb43",
  exit 0 after 42 s (2026-12-10 18:44 ET)
- [x] Read back as the Gold reader: no value outside the mask in a CUSIP column, a Security's binding key or a Set Aside
  CUSIP. `check_gold.py` on hosted Gold, 801 s: no finding; 116 of 116 views; no text column shows a CUSIP (three columns
  pass the check digit at the chance rate, about one shaped token in ten). The check first stopped on a name clash and
  then flagged the master names from a sample of 3 shaped tokens; read whole, 63 of 636 pass, the chance rate; both fixed
  in #2570 (2026-12-10 18:44 ET)
- [x] Five Security names in `DIM_SECURITY` hold a token that passes the CUSIP check digit (a CUSIP written into the
  name by its source): masked (operator, 2026-12-10: "Fix any pending data issues"). The master view shows the mask for a
  whole token shaped like a masked identifier (its rule's shape) in a name of a kind `masked_in_names` lists (security),
  and keeps every other word. Test first: a Security name kept the CUSIP (failed: `'INVENTED NOTE 99X12A349 2030'`); a
  Company's name is kept as it is; Gold tests 49. The Snowflake expression, run on literals as the Gold reader, masks a
  token in a name and alone and leaves a longer word and a name with none as they are (2026-12-10 14:35 ET)
- [x] Learning → skill: data-modeling `GOLD.md` names the masking of source keys by kind and identifier values by
  namespace (2026-12-10 14:08 ET)
