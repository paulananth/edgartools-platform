# Adaptive data profiling: methods and sources

Date: 2026-12-08. Scope: how a profiler decides how deep to look, what to sample and when to stop, for data scientists and data engineers.

Conventions: **[S]** = sourced fact, with the URL that owns it and how it was read. **[D]** = my derivation from the cited facts. **[R]** = my recommendation. Every sourced claim names the page it came from; "read" means the text was fetched and quoted, "not read" means it was not.

## 1. Sources and what was read

| Ref | Source | Status |
|---|---|---|
| S1 | Abedjan, Golab, Naumann, "Profiling relational data: a survey", VLDB J 24(4), 2015. https://doi.org/10.1007/S00778-015-0389-Y | Landing page reached via search only; Springer returned a login redirect; HPI PDF https://hpi.de/oldsite/fileadmin/user_upload/fachgebiete/naumann/publications/2015/dataprofiling_main.pdf returned a binary stream that could not be read. **Not read in full.** |
| S2 | Provost, Jensen, Oates, "Efficient progressive sampling", KDD 1999. DOI 10.1145/312129.312188 (from search results) | ACM page returned 403. A third-party PDF copy (https://www.Gwern.net/doc/ai/1999-provost-2.pdf) was not readable. **Not read.** |
| S3 | Flajolet, Fusy, Gandouet, Meunier, "HyperLogLog: the analysis of a near-optimal cardinality estimation algorithm", 2007. https://algo.inria.fr/flajolet/Publications/FlFuGaMe07.pdf | Binary PDF, text not extractable. **Not read.** |
| S4 | Heule, Nunkesser, Hall, "HyperLogLog in practice" (HLL++), EDBT 2013. https://research.google.com/pubs/archive/40671.pdf (redirects to a static host) | Binary PDF, text not extractable. **Not read.** |
| S5 | Karnin, Lang, Liberty, KLL sketch, arXiv:1603.05346. https://arxiv.org/abs/1603.05346 | Abstract read. |
| S6 | arXiv:2102.09299, t-digest vs. ReqSketch evaluation. https://arxiv.org/abs/2102.09299 | Abstract read; author list not captured. |
| S7 | Snowflake, `APPROX_COUNT_DISTINCT`. https://docs.snowflake.com/en/sql-reference/functions/approx_count_distinct | Read. |
| S8 | Snowflake, `APPROX_PERCENTILE`. https://docs.snowflake.com/en/sql-reference/functions/approx_percentile | Read. |
| S9 | Snowflake, `SAMPLE` / `TABLESAMPLE`. https://docs.snowflake.com/en/sql-reference/constructs/sample | Read. |
| S10 | Snowflake, data metric functions intro. https://docs.snowflake.com/en/user-guide/data-quality-intro | Read. |
| S11 | Snowflake, system data metric functions. https://docs.snowflake.com/en/user-guide/data-quality-system-dmfs | Read (schedule statements only). |
| S12 | Deequ README. https://github.com/awslabs/deequ | Read; version shown as 2.0.21-spark-3.5 in the install snippet. |
| S13 | Deequ example, algebraic states. https://raw.githubusercontent.com/awslabs/deequ/master/src/main/scala/com/amazon/deequ/examples/algebraic_states_example.md | Read. |
| S14 | Deequ example, anomaly detection. https://raw.githubusercontent.com/awslabs/deequ/master/src/main/scala/com/amazon/deequ/examples/anomaly_detection_example.md | Read. |
| S15 | Deequ analyzers `ApproxCountDistinct.scala` and `ApproxQuantile.scala`. https://raw.githubusercontent.com/awslabs/deequ/master/src/main/scala/com/amazon/deequ/analyzers/ | Read. |
| S16 | Spark `HyperLogLogPlusPlus.scala`. https://raw.githubusercontent.com/apache/spark/master/sql/catalyst/src/main/scala/org/apache/spark/sql/catalyst/expressions/aggregate/HyperLogLogPlusPlus.scala | Read (doc comments). |
| S17 | Great Expectations docs landing. https://docs.greatexpectations.io/docs/ | Read; shows "Version: 1.25.0". Data Assistants and sampling not on this page. |
| S18 | ydata-profiling, big data guide. https://docs.profiling.ydata.ai/latest/features/big_data/ | Read. |
| S19 | Soda docs. https://docs.soda.io/ and an anomaly-detection URL | Landing page had no profiling content; the anomaly page returned "Page Not Found". **Soda behaviour is not described below.** |
| S20 | Charikar, Chaudhuri, Motwani, Narasayya, "Towards estimation error guarantees for distinct values", PODS 2000. DOI 10.1145/335168.335230 | Redirected to a legacy ACM URL, not fetched. **Not read.** |
| S21 | Hanley, Lippman-Hand, JAMA 1983 ("zero numerators") | Not opened. The rule-of-three statement is only a secondary summary (https://en.wikipedia.org/wiki/Rule_of_three_(statistics)). |

## 2. Profiling surveys (S1, not read in full)

- [S] S1 is the survey that classifies profiling tasks (single-column, multi-column, dependencies) and reviews tools. Source: the DOI and the HPI PDF listed in table row S1; the search summary for the paper says the same, but the body was not read.
- Not verified: the statement that unique-column-combination and inclusion-dependency discovery grows exponentially with the number of columns. Do not cite it from this note; read S1 section by section before citing.

## 3. Progressive and adaptive sampling (S2, not read)

- [S] The search summary for S2 describes progressive sampling as starting with a small sample and enlarging it while accuracy keeps improving, and reports a geometric schedule as efficient in an asymptotic sense. This is a search summary, not the paper text. Treat it as unverified.
- [S] The paper is about learner accuracy, not profiling statistics. Any transfer to profiling is my recommendation.
- Cannot guarantee (from the paper's own framing, unverified here): a plateau-based stop can end early when the learning curve flattens before the answer has converged.
- [D] A progressive-sampling stop rule can only be as good as its convergence test. For profiling, the test should be on the measured quantity itself, with a stated interval, not on a model's accuracy.

## 4. Sketches: distinct counts and quantiles

| Sketch / function | Claim | Source |
|---|---|---|
| HyperLogLog, Snowflake `APPROX_COUNT_DISTINCT` | "Uses HyperLogLog to return an approximation of the distinct cardinality of the input." No relative error or bound is stated on the page. Deterministic for the same input. | S7 (read) |
| HLL error formula, 1.04/√m | Not verified: S3 and S4 could not be read, so the formula is not quoted here. | S3, S4 (not read) |
| Spark `approx_count_distinct` (HLL++) | "relativeSD defines the maximum relative standard deviation allowed." Defaults to 0.05. | S16 (read) |
| Deequ `ApproxCountDistinct` | Uses HyperLogLog++; "stateful" aggregation with merge helpers. No error parameter on the analyzer. | S15 (read) |
| Snowflake `APPROX_PERCENTILE` | "uses an improved version of the t-Digest algorithm." "The size of the data set and the skew in the data set affect the accuracy." No numeric bound. Returned values "are not necessarily in the data set." | S8 (read) |
| Deequ `ApproxQuantile` | Delegates to Spark's `ApproximatePercentile`. `relativeError` in [0,1], default 0.01; 0.0 gives the exact quantile "while increasing the computational load." | S15 (read) |
| KLL | Rank error: additive error εn with probability at least 1−δ. Space O((1/ε) log log(1/δ)), with a matching lower bound, per the abstract. | S5 (abstract) |
| t-digest | Abstract: crafted inputs can induce "an almost arbitrarily large error"; fails "even on i.i.d. samples from a highly non-uniform distribution"; no formal guarantee stated, unlike ReqSketch. | S6 (abstract) |

Mergeability:
- [S] Snowflake documents `APPROX_COUNT_DISTINCT` combination through `HLL_ACCUMULATE`, `HLL_COMBINE`, `HLL_ESTIMATE` and percentiles through `APPROX_PERCENTILE_ACCUMULATE/COMBINE/ESTIMATE`, listed only under "See also" (S7, S8).
- [S] Deequ states "computes states on data partitions which can be aggregated" and gives per-partition state for "cheaply compute the metrics for the whole table" (S13). Its own note says this is "not fully integrated into our high-level APIs" (S13).
- [D] For incremental profiling, a sketch that merges (HLL registers, KLL/t-digest state) lets a daily run update distinct counts and quantiles without rereading history. Whether a given merge keeps the stated bound depends on the sketch; check that before relying on it.

## 5. Sampling limits

Rare values and uniqueness/inclusion cannot be settled from a sample:

- [D] One duplicate pair survives a Bernoulli sample of fraction f only if both rows are kept: probability f². A sample of 1% finds about 0.01% of duplicate pairs.
- [D] A foreign-key orphan (a child key with no parent) is seen by a sample of child rows with probability f per orphan row; if k orphan rows exist, all are missed with probability (1−f)^k. One orphan in a 1% sample is missed 99% of the time.
- [D] A sample can refute "every row is unique" (it finds a duplicate) but cannot prove it. A sample can refute "every child key has a parent" (it finds an orphan) but cannot prove it.
- [S] Charikar et al. (S20, not read) are the source for a lower bound on distinct-value estimation from a sample; the bound is not quoted here.
- [S] Zero-event rate: the rule of three (3/n as an approximate 95% upper bound after n trials with no event) is attributed to Hanley and Lippman-Hand (S21, not opened); the Wikipedia summary also derives it from (1−p)^n ≈ 0.05. Use it only as a secondary-source rule.

## 6. Snowflake sampling and scheduled metrics

- [S] `BERNOULLI`/`ROW` includes each row with probability p/100; `SYSTEM`/`BLOCK` includes each block with probability p/100. Default is `BERNOULLI`. (S9)
- [S] `SYSTEM`/`BLOCK` is "often faster", "the sample might be biased, in particular for small tables", and a block is "a single micro-partition" in most cases. (S9)
- [S] `SEED` applies only to `SYSTEM`/`BLOCK`; a seed makes the result repeatable for an unchanged table, but a copy of the table may differ. (S9)
- [S] DMF schedules: a table's schedule "must be a cron expression or an interval, not `TRIGGER_ON_CHANGES`" for period-comparison system DMFs; the default schedule runs once an hour; a trigger "so that DMFs run only when the table changes" is suggested to reduce cost. (S10, S11)
- [S] System DMFs named in the sources read: `ROW_COUNT`, `NULL_COUNT`, `UNIQUE_COUNT`, `DUPLICATE_COUNT`, `FRESHNESS`. The sources read do not say whether any DMF samples; the schedule page says nothing about sampling or cost.

## 7. Tools: how they handle incremental, sampled or drift-triggered profiling

| Tool | What the read source says | Source |
|---|---|---|
| Deequ | Incremental metrics from stored per-partition states; `MetricsRepository` persists metrics; anomaly detection compares the current metric with history, e.g. `RelativeRateOfChangeStrategy` (row count "should not be more than double" the prior day). | S12, S13, S14 (read) |
| Great Expectations | Docs page shows version 1.25.0. Did not verify Data Assistants or sampling on this page. | S17 (landing only) |
| Soda | Not described; the pages read had no profiling or anomaly content. | S19 (not usable) |
| ydata-profiling | Samples only when the user asks: "use a portion of it to generate the profiling report", with a disclaimer such as "generated using a sample of 5%". "Minimal mode" is "the recommended starting point for larger datasets". Does not say it samples automatically. | S18 (read) |
| Snowflake DMFs | Scheduled or trigger-on-change; no documented sampling; `UNIQUE_COUNT` and `DUPLICATE_COUNT` are system DMFs; trailing-window counts for period comparison. | S10, S11 (read) |

## 8. Recommendation (not sourced)

**R1. Order of passes.** Run in this order and stop at each step when the stop rule holds:
1. Schema and types from metadata, then a cheap shape pass over a bounded sample (per field: null rate, distinct-count estimate with a sketch, shape/length histogram).
2. Widen only fields that feed a key, a link, a classification or a rule.
3. Full scan for every "for all" claim (see R3).

**R2. Signals that justify widening.** Widen one field when the sample shows: more than one value shape, an unparseable shape, rows that fit no shape, a sketch-estimated distinct count near the row count (a candidate key), or a metric that moves beyond its historical band.

**R3. Always a full scan (or exactly maintained state).** Uniqueness, key/inclusion (foreign-key), not-null, allowed values, and reconciliation totals. A sample cannot prove them (section 5).

**R4. Stop rules.**
- For a distribution or quantile: stop when the sketch or sample interval on the quantity is narrower than the tolerance the caller states.
- For shape discovery: stop when an additional pass adds no new shape.
- For a candidate key: stop when a full verification confirms or refutes it; never stop on a sample alone.
- Always cap the work: a limit on passes and rows, reported when hit.

**R5. What to report.** Each number carries a tag: `measured` (full scan, exact), `sampled` (with sample fraction, method, and seed if any), or `estimated` (sketch, with its stated error bound and confidence). Give the rows read and the scan mode next to every number. Never report a sampled uniqueness as a fact.

**R6. Data-science caller (a question to answer).** The unit of work is the question. Stop when the interval on the answer is narrow enough for the decision. Report the estimate, its interval, and what would change it. Sampling and sketches are acceptable everywhere except for claims the question explicitly makes about all rows.

**R7. Data-engineering caller (a pipeline to trust).** The unit of work is the load. Gate on the exact universal checks (R3) and treat the sketch-based metrics as drift signals against history (Deequ-style relative change). Widen when a metric leaves its band or a schema or shape changes, not on every run. Keep the full-scan evidence with the load so the result can be reproduced.

**R8. Keep the boundary visible.** A profiler reports measurements; meaning, identity and approval stay with the people who own them. Matches the repo's earlier note in `docs/research/data-profiling-adaptive-eda-masterdata-2026-11-21.md`, which says the same about candidate evidence.

## 9. Gaps

- S1, S2, S3, S4, S20 were not read in full. Claims that depend only on them are absent or marked unverified above.
- The HLL error formula and the Charikar lower bound are not stated in this note for that reason.
- Soda profiling/anomaly behaviour and Great Expectations Data Assistants are not described.
- The sampling-bias statement for Snowflake `SYSTEM` is from its doc page; no clustering claim is made because the page does not state one.
