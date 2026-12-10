# The SEC company masters are reloaded under the source's current rules

Status: open
Priority: P2
Type: task
Blocked by: none

## Question

The hosted SEC company masters were loaded under rules that have since changed: a `company` load's plan on 2026-12-10
(image 086bfbcf) would process every delivery again (76,231 documents in `all-76230` and 2,632, 2,598, 2,957 and 2,287 in
the four daily folders) and is refused at the first delivery's old revision ("a source whose rules changed since then is
refused there"). When, and how, are they reloaded under today's rules?

## Parts

- [ ] Name what changed in the source's processing identity since the last load (its rules version, a shared input or
  the policy part acting on it), and whether the masters it made differ
- [ ] Estimate the forced reload (force publish, every delivery) against the 2-hour window, from one bundle's time
- [ ] The operator names the forced reload; it runs, and the company count is read back with its explained count
- [ ] Learning → skill: data-operations (a source whose rules changed is reloaded forced, its deliveries at a new revision)
