# 10. AutoOntology's embedding model runs on this machine

Status: open

NVIDIA's hosted embedding service refused every request ("DEGRADED function cannot be invoked"), which blocked the import of
ticket 09 and the feed of ticket 08. The operator: "yes, switch to the local embedding model", "update the skill" (2026-12-20).

- [x] GoF consult: one service lifecycle (`local_service.py`, a `Service` value) used by the gateway and the embedding model, not a copy per service; no pattern class (2026-12-20 10:17 ET)
- [x] `embedding.py` (`init`, `up`, `check`, `wire`, `unwire`, `stop`): the open Nemotron 3.5 Embed 1B at Q8 on llama.cpp, both downloads pinned by checksum, loopback only, its own key. 11 new tests; the gateway's tests pass on the shared code (2026-12-20 10:17 ET)
- [x] Measured first: 300 stored texts embedded here against their hosted vectors, cosine 0.9999 median and minimum with the app's prefix, 0.26 without; 10 questions gave the same first hit (2026-12-20 10:17 ET)
- [x] Before the switch, both containers' own clients against the local model: 32 stored vectors, least alike 0.9999; 321 texts in the importer's own batches, one of 3,500 words, all embedded in 37 s with no error in the log; about 1.8 GB of memory (2026-12-20 10:17 ET)
- [x] Review: Standards, Spec and GoF by `risky-reviewer`; nothing blocks, GoF says leave it. Fixed: a second `wire` with a new key lost the hosted settings (`'local-invented' == 'hosted-invented'`), a missing app file left empty ones kept (`FileNotFoundError`, where a refusal is expected), and the new table rows stood outside their table. Not valid: "typed times" (the commit script stamped them) (2026-12-20 10:19 ET)
- [x] The sync's embedding probe runs on this machine, where the containers' name for it does not resolve, so the first live sync stopped before it changed a container (`URLError`); it uses this machine's own address. `test_autoontology_model_probe.py` failed first with that error (2026-12-20 10:19 ET)
- [x] Live: OpenMetadata stopped for memory, AutoOntology wired and recreated; `check` passes in both containers, 32 stored vectors each, least alike 0.9999; the import embedded all 1,480 tables and columns (2026-12-20 10:30 ET)
- [x] The Tessl Reviewer's seven findings on #2868, all valid, fixed; failing first: a second app got the first one's settings back (`no replaced settings are kept`), a half-written file stood at its path (`assert not True`), a stalled container check never ended (`no output` after 30 s for `no answer in 1 s`), and the probe rewrote other addresses (`127.0.0.1.example.com`). The check says it reads a sample; the skill's commands run in zsh and leave `EMBED` alone off Apple silicon (2026-12-20 10:30 ET)
- [x] Review of those fixes by `risky-reviewer` on three axes: nothing blocks, no finding to fix, GoF says leave it (2026-12-20 10:30 ET)
- [x] Learning → skill: model-gateway SKILL.md, "Serve the embedding model on this machine" (2026-12-20 10:17 ET)
