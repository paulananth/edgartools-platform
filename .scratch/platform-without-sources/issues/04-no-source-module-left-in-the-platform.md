# No module of one source is left in the platform

Type: task
Status: open
Blocked by: none

## Question

`edgar_warehouse/mdm/sec_company.py` reads one source's contract by name, and nothing imports it (2026-12-10). Remove it,
and find any other module, command or default that names one source (`silver line-items` and `silver measures` go with
the config-only tickets that delete their code).

## Parts

- [ ] Each module, command and default naming one source listed; the unused ones removed, the rest ticketed
- [ ] Learning → skill: mdm-engineering (no module of one source in the platform), or "none"
