# 06. The model gateway acts only on its own listener and passes only a schema answer

Status: resolved

The operator pasted the Tessl Reviewer's findings on the model-gateway skill and asked "fix this tool" (2026-12-19).

- [x] `up`, `check` and `stop` act only on a listener whose command runs litellm on this gateway's config: another service on the port is never signalled and never sent the master key. Failed first: `test_the_listener_running_litellm_on_this_config_is_the_gateway` and its two siblings (`AttributeError: ... no attribute 'owns'`); live, `up` named the running gateway as this one and `check` went ahead (2026-12-19 09:34 ET)
- [x] The structured probe passes only `{"answer": <text>}`. Failed first: `test_a_structured_answer_with_a_field_outside_the_schema_fails` (`no attribute 'judge'`) (2026-12-19 09:34 ET)
- [x] A quoted setting reads without its quotes. Failed first: `test_a_quoted_setting_reads_without_its_quotes` (`{'OPENAI_API_KEY': '"sk-invented"'} != {'OPENAI_API_KEY': 'sk-invented'}`) (2026-12-19 09:34 ET)
- [x] A malformed completion is a `failed` line, not an abort; a gateway that does not answer in 90 s is stopped (2026-12-19 09:34 ET)
- [x] SKILL.md: `stop` and `up` after `init` changes the models; containers are recreated through `catalog-services.sh sync-auto` (2026-12-19 09:34 ET)
- [x] Live: `check --container` PASS for both roles in `auto-ontology` and `auto-ontology-ingestion-service` (2026-12-19 09:34 ET)
- [x] Review: Standards, Spec and GoF on `risky-reviewer` (the script handles credentials) (2026-12-19 09:34 ET)
- [x] Learning → skill: model-gateway SKILL.md step 5 (the gateway acts only on its own listener) and the refusal table (2026-12-19 09:34 ET)
- [x] Tessl round 2: the gateway is the process `up` started and recorded in `gateway.pid` (owner-only), while it listens on the port as this user; a command line counts for nothing, so a folder with a space works and a process advertising the same arguments is not the gateway. Failed first: `test_another_service_on_the_port_is_not_the_gateway_whatever_it_runs` and four siblings (`no attribute 'owned'`), `test_a_folder_with_a_space_records_and_reads_the_process` (`no attribute 'PID'`). Live: with a stand-in server on the port, `up` refused and `stop` left it running; the gateway then started, recorded its process, and `check --container` passed in both containers (2026-12-19 09:42 ET)
- [x] Tessl round 2: the SKILL's "sync-auto loads the checkout's override" holds once the AutoOntology sync change merges; this merges after it (2026-12-19 09:42 ET)
- [x] Tessl round 3: `up` records its process only once that process listens on the port and answers, and stops it if the record cannot be written. Proved live, not by a unit test (it is process launch): two `up` at once left one listener, recorded, while the other exited recording nothing; with the record unwritable the gateway stopped and the port was free; restored, `check --container` PASS in both containers (2026-12-19 09:47 ET)
