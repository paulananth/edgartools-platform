# Review entries to sign: tables with no quality rule

Each row is a table that states no `dq_check`. A steward who signs its review gives the words; the entry then reads
`dq_review: {profiled: <day>, rows: <rows>, findings: 0, words: [<the steward's words>]}` in the table's silver spec.
`findings: 0` means every defect the profile measured is carried by a check. The profile items listed under **Open items**
were measured on rows and judged no check ([GENERATE](../../../skills/data-quality/GENERATE.md), section 6): the steward confirms
that judgement with the words. A table with no profile needs one first. Counts only; no value from the data.

53 tables: 50 profiled, 3 to profile.

| Source | Table | Profiled | Rows | Open items (kind: profile items with failing rows) | Other gaps |
|---|---|---|---|---|---|
| iapd.adv.fund | fund_administrator | 2026-12-16 | 185684 | hierarchy_invalid 1, placeholder 1 |  |
| iapd.adv.fund | fund_adviser_foreign_regulator | 2026-12-16 | 11000 | none |  |
| iapd.adv.fund | fund_adviser_listed_17b | 2026-12-16 | 4127 | carried_value_disagrees 2 |  |
| iapd.adv.fund | fund_adviser_listed_18b | 2026-12-16 | 40748 | none |  |
| iapd.adv.fund | fund_adviser_role | 2026-12-16 | 162877 | none |  |
| iapd.adv.fund | fund_auditor | 2026-12-16 | 157240 | hierarchy_invalid 1, placeholder 2 |  |
| iapd.adv.fund | fund_custodian | 2026-12-16 | 328992 | carried_value_disagrees 4, hierarchy_invalid 1, placeholder 4 |  |
| iapd.adv.fund | fund_feeder_link | 2026-12-16 | 27044 | carried_value_disagrees 5 |  |
| iapd.adv.fund | fund_filing_or_relying_adviser | 2026-12-16 | 74335 | none |  |
| iapd.adv.fund | fund_foreign_regulator | 2026-12-16 | 45999 | none |  |
| iapd.adv.fund | fund_general_partner | 2026-12-16 | 269456 | none |  |
| iapd.adv.fund | fund_manager | 2026-12-16 | 35384 | none |  |
| iapd.adv.fund | fund_marketer | 2026-12-16 | 131092 | hierarchy_invalid 2 |  |
| iapd.adv.fund | fund_marketer_website | 2026-12-16 | 65013 | hierarchy_invalid 1 |  |
| iapd.adv.fund | fund_offering_file | 2026-12-16 | 171607 | none |  |
| iapd.adv.fund | fund_other_name | 2026-12-16 | 38732 | carried_value_disagrees 2 |  |
| iapd.adv.fund | fund_prime_broker | 2026-12-16 | 38168 | hierarchy_invalid 1, placeholder 2 |  |
| iapd.adv.fund | fund_solicited_adviser | 2026-12-16 | 17977 | carried_value_disagrees 3 |  |
| sec.company-facts | company_line_item_input | 2026-12-16 | 6610 | none | company_line_item_input has no lineage: no target of this source lands it |
| sec.company-facts | company_measure_input | 2026-12-16 | 411753 | none | company_measure_input has no lineage: no target of this source lands it |
| sec.company-facts | company_split | 2026-12-16 | 147 | none | company_split has no lineage: no target of this source lands it |
| sec.ipo | ipo_filing | 2026-12-16 | 64604 | none |  |
| sec.ncen.class | ncen_fund_class_shares | 2026-12-16 | 31265 | carried_value_disagrees 2, shape_outlier 1 |  |
| sec.ncen.fund | ncen_fund_credit_line | 2026-12-16 | 12495 | none |  |
| sec.ncen.fund | ncen_fund_credit_line_lender | 2026-12-16 | 44793 | none |  |
| sec.ncen.fund | ncen_fund_debt_default | 2026-12-16 | 4 | none |  |
| sec.ncen.fund | ncen_fund_exchange | 2026-12-16 | 4727 | shape_outlier 1 |  |
| sec.ncen.fund | ncen_fund_interfund_borrowing | 2026-12-16 | 2760 | none |  |
| sec.ncen.fund | ncen_fund_interfund_lending | 2026-12-16 | 2436 | none |  |
| sec.ncen.fund | ncen_fund_lending_indemnity_provider | 2026-12-16 | 31965 | shape_outlier 1 |  |
| sec.ncen.fund | ncen_fund_master | 2026-12-16 | 150 | carried_value_disagrees 2, hierarchy_invalid 1, placeholder 2 |  |
| sec.ncen.fund | ncen_fund_rights_offering | 2026-12-16 | 21 | placeholder 1 |  |
| sec.ncen.fund | ncen_fund_security_item | 2026-12-16 | 1426 | placeholder 2 |  |
| sec.ncen.registrant | ncen_filing | 2026-12-16 | 3371 | carried_value_disagrees 2, shape_outlier 2 |  |
| sec.ncen.registrant | ncen_registrant_director_file_number | 2026-12-16 | 24150 | none |  |
| sec.ncen.registrant | ncen_registrant_release | 2026-12-16 | 3868 | shape_outlier 1 |  |
| sec.ncen.registrant | ncen_registrant_termination | 2026-12-16 | 1029 | carried_value_disagrees 1 |  |
| sec.ncen.registrant | ncen_registrant_valuation_change | 2026-12-16 | 311 | none |  |
| sec.ncen.registrant | ncen_registrant_valuation_change_series | 2026-12-16 | 18 | none |  |
| sec.ncen.registrant | ncen_registrant_website | 2026-12-16 | 3963 | none |  |
| sec.ncen.registrant | ncen_unit_trust | 2026-12-16 | 3371 | none |  |
| sec.ncen.registrant | ncen_unit_trust_contract_security | 2026-12-16 | 3830 | carried_value_disagrees 2 |  |
| sec.ncen.registrant | ncen_unit_trust_divestment | 2026-12-16 | 6 | none |  |
| sec.ncen.registrant | ncen_unit_trust_held_security | 2026-12-16 | 6 | none |  |
| sec.ncen.registrant | ncen_unit_trust_series | 2026-12-16 | 3143 | placeholder 1 |  |
| sec.nport.fund | nport_fund_report | 2026-12-16 | 14416 | carried_value_disagrees 3 |  |
| sec.ownership | insider_reporting_owner | 2026-12-16 | 9247 | none |  |
| sec.prospectus | prospectus_cover_line | 2026-12-16 | 6 | none |  |
| sec.prospectus | prospectus_underwriter | 2026-12-16 | 22 | none |  |
| sec.registration | registration_balance_sheet_line | needs a profile |  | none |  |
| sec.registration | registration_cash_flow_line | needs a profile |  | none |  |
| sec.registration | registration_income_statement_line | needs a profile |  | none |  |
| sec.thirteenf.securities | thirteenf_holding | 2026-12-16 | 312711 | carried_value_disagrees 2, check_digit 2 |  |
