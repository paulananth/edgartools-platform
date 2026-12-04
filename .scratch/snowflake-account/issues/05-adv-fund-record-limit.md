# The all-sources load fails on a fund reader's record limit

Status: open

`adv-fund-custodian-ia` stops with `limit_exceeded: more than 100000 records`, and the steps behind it never run.
The operator agreed the worker change, and asked to deploy, finish the pending steps and test several lanes (2026-12-04).

## Parts

- [x] Cause reproduced on a local monthly file: the 2026-03 custodian member reads 112,197 records, over the reader's 100,000; the other 79 reads of the 40 limited readers on the 2026-03 and 2026-06 files pass (engine read, local captures) (2026-12-04 16:31 ET)
- [x] Remove the size bounds from the 40 `iapd.adv.fund` readers and from the reader drafting script; the archive keeps the worker's 32 MiB default; with nothing stated the engine's defaults apply to the rest: 10,000,000 records and 512 MiB for an unzipped member (`rules check --source iapd.adv.fund` ok) (2026-12-04 16:31 ET)
- [x] `source.read` takes a contract that states no record limit; test `test_a_contract_need_not_state_a_record_limit` failed before the fix with `ValueError: source.read requires a limit of 1..100000000 records` (2026-12-04 16:31 ET)
- [x] `fund_custodian_ia` loaded end to end on a disposable local store from both monthly files: 112,197 and 20,169 rows in `silver.fund_custodian` (2026-12-04 16:31 ET)
- [x] A Parquet file with no stated limit frames too (GoF review finding); `test_a_parquet_contract_need_not_state_a_limit` failed before with `KeyError: 'limits'` (2026-12-04 16:32 ET)
- [x] Code review, three axes on the `reviewer` agent: Parquet `KeyError` and the weak test assertion fixed; the engine defaults are stated above (2026-12-04 16:32 ET)
- [ ] ~~`test_the_worker_accepts_the_contract` has no case (it skips with an empty parameter set), so no test reads the shipped contracts through the worker's checks~~ deferred to a follow-up: found while testing this fix
- [ ] Loader image deployed
- [ ] The pending steps load on the new account
- [ ] Several lanes seen working in that load
- [x] Learning → skill: data-onboarding MAP says a file read whole states no record limit of its own (2026-12-04 16:31 ET)
