# A fresh install with no source passes init, rules check, doctor, readiness and an empty Gold

Type: task
Status: open
Blocked by: none

## Question

Does the platform installed from its bundle, on disposable stores, with an empty `sources/` and no SEC configuration,
pass `init`, `rules check`, `doctor`, the readiness gate and an empty Gold build? Each step that fails or names a source is
a finding, ticketed on this map. This is first: it shows what the tickets below miss.

## Parts

- [ ] The install and its steps, on disposable stores, with the source folders and the SEC Gold and mirror configuration
  left out; each refusal or source name found, counted and ticketed
- [ ] A test that keeps it so (the skill bundle test's empty Rules Database, extended to no source)
- [ ] Learning → skill: data-platform (install with no source)
