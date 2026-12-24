# The gateway sets how hard a model reasons

Status: resolved

Operator (2026-12-24): "can you increase the reasoning effort for gpt-6-luna".

## Checklist

- [x] `gateway.py init --effort` sets the reasoning effort of every served model: `test_every_served_model_reasons_as_hard_as_init_was_told` failed first (`assert [each["litellm_params"] for each in models] == [...]`: neither model's settings held `reasoning_effort`) (2026-12-24 13:42 ET)
- [x] The model-gateway skill says how to set it (2026-12-24 13:42 ET)
- [x] Both roles served by gpt-6-luna at high effort, the gateway's check passing (`check`: plain ok, structured ok) (2026-12-24 13:42 ET)
- [x] Learning → skill: model-gateway, step 2, how to set the effort (2026-12-24 13:42 ET)
