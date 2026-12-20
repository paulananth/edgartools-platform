# 10. AutoOntology's embedding model runs on this machine

Status: open

NVIDIA's hosted embedding service refused every request ("DEGRADED function cannot be invoked"), which blocked the import of
ticket 09 and the feed of ticket 08. The operator: "yes, switch to the local embedding model", "update the skill" (2026-12-20).

- [x] GoF consult: one service lifecycle (`local_service.py`, a `Service` value) used by the gateway and the embedding model, not a copy per service; no pattern class (2026-12-20 10:17 ET)
- [x] `embedding.py` (`init`, `up`, `check`, `wire`, `unwire`, `stop`): the open Nemotron 3.5 Embed 1B at Q8 on llama.cpp, both downloads pinned by checksum, loopback only, its own key. 11 new tests; the gateway's tests pass on the shared code (2026-12-20 10:17 ET)
- [x] Measured first: 300 stored texts embedded here against their hosted vectors, cosine 0.9999 median and minimum with the app's prefix, 0.26 without; 10 questions gave the same first hit (2026-12-20 10:17 ET)
- [x] Before the switch, both containers' own clients against the local model: 32 stored vectors, least alike 0.9999; 321 texts in the importer's own batches, one of 3,500 words, all embedded in 37 s with no error in the log; about 1.8 GB of memory (2026-12-20 10:17 ET)
- [ ] Review: Standards, Spec and GoF (`risky-reviewer`: keys, an app's env file)
- [ ] Live: OpenMetadata stopped for memory, AutoOntology wired and recreated, `check` passes in both containers
- [x] Learning → skill: model-gateway SKILL.md, "Serve the embedding model on this machine" (2026-12-20 10:17 ET)
