# Provider hosts and capabilities are configuration

Type: task
Status: resolved
Blocked by: none

## Question

`edgar_warehouse/workers/provider_transport.py` names four SEC hosts (`SEC_HOSTS`) and a `sec.conditional` capability. Move
each provider's hosts and request capabilities to `sources/providers.yaml`, so the transport names no provider, and prove
the SEC requests unchanged (the capture tests) and a provider with no entry refused.

## Parts

- [x] Hosts and the identity rule read from the provider registry; the transport names no provider; capture tests unchanged (2026-12-11 19:06 ET):
  - `sources/providers.yaml` lists each provider's hosts under `providers` (SEC: four hosts and `identity: email`; GLEIF and OpenFIGI one each); a host two providers list is refused
  - each feed names its `provider`; loading the source puts the provider's entry into the frozen feed (`files.load_source`), and `write_source` writes the name back; a feed whose URL prefix is on a host its provider does not list is refused (`acquisition`)
  - the `sec.conditional` capability is gone: the three SEC feeds are `http.conditional`; `provider_transport.approved_url` takes the provider's hosts, `SEC_HOSTS` and `provider_resource` are gone
  - the capture's lease is `provider:<name>` (`provider_capture`, and the capture target's step in `shape`); the email in the identity is asked by the provider's entry (`provider_capture.identity_for`)
  - each `capture.yaml` names its provider; `scripts/ops/sec_daily_capture.py` takes its hosts from it, the GLEIF and OpenFIGI captures from their feed
  - failing first: `tests/unit/test_provider_registry.py` (6 of 7) and `test_provider_transport.py::test_a_url_is_approved_only_on_a_host_its_provider_lists` ("DID NOT RAISE"); 355 capture, shape and catalog tests, 56 capture integration and engine tests, and `rules check` on every source pass
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered (2026-12-11 19:06 ET):
  - a feed that writes its provider's hosts itself is refused (`files.load_source`), so no feed can take an SEC host out of the SEC's one request rate: `test_a_feed_that_writes_its_providers_hosts_itself_is_refused`
  - the tests that write a source to a folder of their own put the registry beside it (`tests/mdm/test_quality.py`, `test_configured_bookkeeping_postgres.py`)
  - `skills/bookkeeping/SKILL.md` names the lease `provider:<name>`
  - GoF: "leave it"; its pre-code consult moved the provider from a host lookup to a name the feed gives
  - 4,545 unit, MDM and architecture tests and 55 Bookkeeping and local-store integration tests pass
- [x] How a feed is fetched (its provider, URLs, capabilities, completeness, authorizations, secret header) and `capture.yaml` are left out of a source's processing identity (`changed_files.HOW_FETCHED`), as a target's grain is: `tests/unit/test_source_inputs_are_no_rules.py::test_how_a_feed_is_fetched_changes_no_processing_identity` failed first (the capture file and the feed's provider counted). This change itself moves the identity of the 10 sources it touches (gleif, iapd.adv, openfigi, sec.company, sec.company-facts, sec.nport.fund, sec.ownership, sec.prospectus, sec.registration, sec.thirteenf.securities; 13 others unchanged), so their next load processes their files once more (2026-12-11 19:06 ET)
- [x] Learning → skill: data-operations PROVIDERS, "A provider's hosts are its registry entry"; `docs/configured-capture.md` says the same (2026-12-11 19:06 ET)
