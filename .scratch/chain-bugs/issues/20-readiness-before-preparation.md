# 20. A load's readiness comes before its preparation, and a refusal is asked once

Status: resolved

A Tessl review of #2829/#2830 (a delivery with nothing new asks the store twice) found two real points; the operator
said yes to fixing both (2026-12-19: "yes").

- [x] A target that declares a preparation step is checked (tables, deployed policy, registration) before the preparation runs, since GLEIF's preparation commits merges in MDM. Test `test_a_target_that_prepares_is_checked_before_its_preparation_writes` failed with `DID NOT RAISE RunStopped` (the preparation ran); passes with the fix (2026-12-19 08:29 ET)
- [x] A refused check stops every bundle after asking once: the refusal is kept and raised for each later bundle before it prepares. Test `test_a_refused_check_stops_every_bundle_after_asking_once` failed with `assert (2, 2) == (1, 1)`; passes with the fix (2026-12-19 08:29 ET)
- [x] A delivery with nothing new whose target prepares nothing still asks none of it (`test_a_delivery_whose_documents_are_all_loaded_checks_nothing_it_would_only_need_to_submit` passes); the 11 load contract tests pass (2026-12-19 08:29 ET)
- [x] Review: Standards, Spec and GoF (reviewer): Standards none, GoF leave it; Spec: with `--bundles N` the bundles already started when the refusal comes have prepared their files. Kept: a bundle learns it has something new only by preparing, so asking first would ask a delivery with nothing new; each still stops before it submits, and no bundle started after the refusal prepares (2026-12-19 08:29 ET)
- [x] Learning → skill: data-operations SKILL.md, "Loads each bundle": the checks come before a target's preparation, which writes, and a refusal stops every bundle (2026-12-19 08:29 ET)
