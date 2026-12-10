# Provider hosts and capabilities are configuration

Type: task
Status: open
Blocked by: none

## Question

`edgar_warehouse/workers/provider_transport.py` names four SEC hosts (`SEC_HOSTS`) and a `sec.conditional` capability. Move
each provider's hosts and request capabilities to `sources/providers.yaml`, so the transport names no provider, and prove
the SEC requests unchanged (the capture tests) and a provider with no entry refused.

## Parts

- [ ] Hosts and capabilities read from the provider registry; the transport names no provider; capture tests unchanged
- [ ] Learning → skill: data-operations PROVIDERS (a provider's hosts are its registry entry)
