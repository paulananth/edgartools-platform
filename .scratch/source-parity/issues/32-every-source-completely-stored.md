# Every source is completely mastered and stored

Type: task
Status: open
Blocked by:

## Question

The operator's ruling: a source is completely mastered and stored, a must in the onboarding skill, overridable only by the operator's recorded word. Audit every source against it: list its tables or members and where each lands (a master field in MDM, any other fact in silver), and write a ticket part for each fact left out. Known gaps from earlier decisions: the private fund tables of the Form ADV monthly file (Schedule D) have no silver table; the sources whose silver was decided "none" (the N-CEN and N-PORT registrant, fund, adviser and class tables, OpenFIGI answers, GLEIF's own code lists) each need their left-out columns and members named.

## Checklist

- [ ] One list per source: every table, column and member of its delivery, and where it lands
- [ ] Each fact left out has a part (a silver spec and reader) or the operator's recorded word
- [ ] The `iapd.adv.fund` Schedule D private fund facts land in silver (ticket 18)
- [x] Rule in the skill: data-onboarding TARGETS.md "Meaningful names, a must" (a table is named for what it holds, never the provider's file or section code; 2026-12-02 16:17 ET)
- [ ] Every silver table the audit adds has a meaningful name, approved one at a time
- [ ] Learning → skill: data-onboarding TARGETS.md "Complete, a must" (done with this ticket's first commit)
