# Frozen exact-score dependence: held-year results — 2026-12-08

Tier 2 Bo3 and GC Bo3 are **WIN** under the original frozen rule. Tier 1 Bo3 and Tier 2 Bo5 are **NOT PROVEN**. These are retrospective conditional exact-score comparisons on the frozen raw-Elo conditional baseline. Tier 1’s live primary has been the fast/slow ensemble since 1ec45a3; no ensemble variant was scored here. Each supplied series-win probability remains unchanged. This changes neither ratings nor primary forecasts.

The already-consulted historical years are **not a pristine prospective holdout**. The model-lab and GC K, signal, ensemble, side and stage labs document repeated consultation and rejected variants. Paired t is the preregistered descriptive test; match dependence, repeated historical use and four cell comparisons limit its interpretation. A qualifying result only warrants a later owner ask for a shadow exact-score column. No promotion, deployment, ledger change, or scheduled matchday recovery is authorized or claimed.

## Execution evidence

The [execution registration](2026-12-08-exact-score-execution.md) preserves the original part 2 rule verbatim, the split, all six snapshot eligibility counts, and the four fixed chosen cells. The [original registration and part 1 results](2026-10-19-exact-score-dependence.md) and part 1 implementation are unchanged.

Registration written: `2026-12-08T06:08:05.672532+00:00`. Real scoring started: `2026-12-08T06:09:13.153714+00:00`; completed: `2026-12-08T06:09:15.205692+00:00`. Registration SHA-256: `97bccc87521671a9c7af054c18700254540b645e1903f7c654fe49a87adb7437`. Worker DuckDB SHA-256: `983f09f90321627c3d810996ca09723d1ee27cb9205f575ca32a1aa6f9c5f3d5`. Registration output retains the same registration hash. The scorer checks snapshot, original document, part 1 code, split and counts before fitting or scoring, and refuses to overwrite an existing run. The registration command computed only eligibility counts and full ordered replay equality, without held-year loss or outcome rates.

Commands, in order (no install or network):

```text
PYTHONPATH=src:. /opt/proj/venv/bin/python -m research.exact_score_held_year register > docs/research/2026-12-08-exact-score-registration-output.txt
PATH=/opt/proj/venv/bin:$PATH PYTHONPATH=src:. python -m pytest -q -p no:cacheprovider tests/research/test_exact_score_dependence.py tests/research/test_exact_score_held_year.py
PYTHONPATH=src:. /opt/proj/venv/bin/python -m research.exact_score_held_year score > docs/research/2026-12-08-exact-score-scoring-output.txt 2>&1
```

There was exactly one real held-year scoring invocation. [Raw output](2026-12-08-exact-score-scoring-output.txt) and [structured completed run](2026-12-08-exact-score-run.json) are retained. Tables below are rendered from the retained JSON, without rescoring. Synthetic tests may exercise fixtures repeatedly. The advertised shell Python was absent; the preinstalled venv and explicit PYTHONPATH were used.

## Snapshot and fitting

Read-only worker snapshot only, through 2026-12-07 by maximum stored completion date. No assertion that this copy is complete or current. The unchanged `load_snapshot` uses full ordered `match_sequence` replays for (1,2) and (3,) separately, `margin_signal`, production `elo_k`, and `assert_elo_equality` on every replay row before filtering. This retains the same part 1 raw-Elo probability source, including current production skip-unscored behavior, K=48 for Tier 1, K=0 for Tier 2 updates, K=192 for GC, and no side bonus. Held-year labels advance ratings only after each match prediction, as required for sequential replay; they never fit theta.

Eligibility uses the unchanged `filter_legal_scores`, including its existing format fallback. The historical label `forfeit_missing_score` recognizes missing series map scores, not verified forfeits. No new filtering, rating model, parameter grid, exclusions or test-loss selection was introduced.

| Cell | October 2025 n | Current 2025 n | October 2026 n | Current 2026 n | Change in 2026 | Status |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Tier 1 Bo3 | 468 | 468 | 588 | 1200 | +612 | Fixed chosen cell |
| Tier 1 Bo5 | 30 | 30 | 34 | 50 | +16 | Excluded; no outcome scoring |
| Tier 2 Bo3 | 2276 | 2276 | 2809 | 4991 | +2182 | Fixed chosen cell |
| Tier 2 Bo5 | 145 | 145 | 108 | 115 | +7 | Fixed chosen cell |
| GC Bo3 | 2018 | 2018 | 1755 | 1773 | +18 | Fixed chosen cell |
| GC Bo5 | 51 | 51 | 55 | 58 | +3 | Excluded; no outcome scoring |

All 2025 counts and tuning n match October. No cell selection changed. The snapshot shows growth but counts alone cannot establish the provenance of every addition or rule out revisions. Full pool/year/reason filter counts are retained in the registration.

One theta per chosen pool/format, fitted once on eligible years through 2024 by reused `fit_theta`, bounded optimizer [-2,2], xatol=1e-8. No rolling refit or later outcome is supplied to the optimizer.

| Cell | Tuning n | Theta | 2025 paired t | 2026 paired t | Frozen verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| Tier 1 Bo3 | 9017 | 0.804966 | -3.781881 | 2.345255 | NOT PROVEN |
| Tier 2 Bo3 | 6434 | 0.710726 | 6.046337 | 20.956916 | WIN |
| Tier 2 Bo5 | 295 | 0.414436 | -0.158303 | 1.986055 | NOT PROVEN |
| GC Bo3 | 4878 | 0.852740 | 4.263894 | 6.326977 | WIN |

**Exact verdict:** WIN only when paired t (independent loss minus C loss) is strictly above 2 in BOTH years, and C sweep calibration gap is no larger in BOTH years; otherwise NOT PROVEN. Per-score gaps and Brier never enter the verdict. Tier 1 Bo3 fails t and calibration in 2025. Tier 2 Bo5 fails t in both years (2026 t=1.986055 is below 2) and calibration in 2025.

## Loss and sweep calibration

Brier is the mean sum of squared errors across all legal score classes, without division by the class count. Sweep probability sums both winner orientations. Gaps are absolute mean predicted probability minus observed frequency on identical rows. Conditional/full paired loss differences agree within 1e-12 because full loss = conditional loss + unchanged series winner loss. All reported decimals are rounded; verdicts use unrounded values.

| Cell | Year | n | Model | Conditional log loss | Full log loss | Multiclass Brier | Predicted sweep | Observed sweep | Sweep gap |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tier 1 Bo3 | 2025 | 468 | independent | 0.694935 | 1.334307 | 0.722388 | 0.535224 | 0.538462 | 0.003238 |
| Tier 1 Bo3 | 2025 | 468 | C | 0.765439 | 1.404812 | 0.764286 | 0.717364 | 0.538462 | 0.178903 |
| Tier 1 Bo3 | 2026 | 1200 | independent | 0.687294 | 1.354448 | 0.732646 | 0.515671 | 0.643333 | 0.127662 |
| Tier 1 Bo3 | 2026 | 1200 | C | 0.661139 | 1.328293 | 0.720500 | 0.702848 | 0.643333 | 0.059514 |
| Tier 2 Bo3 | 2025 | 2276 | independent | 0.689289 | 1.377737 | 0.743899 | 0.508398 | 0.652900 | 0.144502 |
| Tier 2 Bo3 | 2025 | 2276 | C | 0.646410 | 1.334859 | 0.724166 | 0.677187 | 0.652900 | 0.024287 |
| Tier 2 Bo3 | 2026 | 4991 | independent | 0.693195 | 1.383790 | 0.748260 | 0.502584 | 0.722100 | 0.219516 |
| Tier 2 Bo3 | 2026 | 4991 | C | 0.598542 | 1.289137 | 0.702960 | 0.672611 | 0.722100 | 0.049489 |
| Tier 2 Bo5 | 2025 | 145 | independent | 1.102352 | 1.816768 | 0.838680 | 0.260957 | 0.289655 | 0.028698 |
| Tier 2 Bo5 | 2025 | 145 | C | 1.104846 | 1.819263 | 0.842388 | 0.347489 | 0.289655 | 0.057834 |
| Tier 2 Bo5 | 2026 | 115 | independent | 1.124622 | 1.833664 | 0.846053 | 0.256263 | 0.382609 | 0.126346 |
| Tier 2 Bo5 | 2026 | 115 | C | 1.087566 | 1.796609 | 0.833170 | 0.342331 | 0.382609 | 0.040278 |
| GC Bo3 | 2025 | 2018 | independent | 0.631100 | 1.218712 | 0.650441 | 0.566714 | 0.699703 | 0.132988 |
| GC Bo3 | 2025 | 2018 | C | 0.594690 | 1.182302 | 0.634496 | 0.747453 | 0.699703 | 0.047751 |
| GC Bo3 | 2026 | 1773 | independent | 0.626960 | 1.217392 | 0.646340 | 0.575811 | 0.728144 | 0.152334 |
| GC Bo3 | 2026 | 1773 | C | 0.570786 | 1.161218 | 0.619991 | 0.753339 | 0.728144 | 0.025194 |

## Each legal-score calibration

| Cell | Year | Score | Observed | Independent predicted | Independent gap | C predicted | C gap |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Tier 1 Bo3 | 2025 | 2-0 | 0.264957 | 0.286518 | 0.021561 | 0.381764 | 0.116806 |
| Tier 1 Bo3 | 2025 | 2-1 | 0.269231 | 0.240640 | 0.028591 | 0.145394 | 0.123836 |
| Tier 1 Bo3 | 2025 | 1-2 | 0.192308 | 0.224136 | 0.031829 | 0.137241 | 0.055066 |
| Tier 1 Bo3 | 2025 | 0-2 | 0.273504 | 0.248705 | 0.024799 | 0.335601 | 0.062096 |
| Tier 1 Bo3 | 2026 | 2-0 | 0.359167 | 0.266266 | 0.092901 | 0.361862 | 0.002695 |
| Tier 1 Bo3 | 2026 | 2-1 | 0.170833 | 0.246157 | 0.075324 | 0.150561 | 0.020272 |
| Tier 1 Bo3 | 2026 | 1-2 | 0.185833 | 0.238172 | 0.052338 | 0.146591 | 0.039242 |
| Tier 1 Bo3 | 2026 | 0-2 | 0.284167 | 0.249405 | 0.034761 | 0.340986 | 0.056819 |
| Tier 2 Bo3 | 2025 | 2-0 | 0.378295 | 0.254586 | 0.123709 | 0.339097 | 0.039199 |
| Tier 2 Bo3 | 2025 | 2-1 | 0.180141 | 0.246061 | 0.065921 | 0.161551 | 0.018590 |
| Tier 2 Bo3 | 2025 | 1-2 | 0.166960 | 0.245541 | 0.078581 | 0.161262 | 0.005697 |
| Tier 2 Bo3 | 2025 | 0-2 | 0.274605 | 0.253812 | 0.020793 | 0.338091 | 0.063486 |
| Tier 2 Bo3 | 2026 | 2-0 | 0.439792 | 0.253151 | 0.186641 | 0.338554 | 0.101238 |
| Tier 2 Bo3 | 2026 | 2-1 | 0.146864 | 0.249560 | 0.102696 | 0.164157 | 0.017293 |
| Tier 2 Bo3 | 2026 | 1-2 | 0.131036 | 0.247855 | 0.116820 | 0.163232 | 0.032196 |
| Tier 2 Bo3 | 2026 | 0-2 | 0.282308 | 0.249433 | 0.032875 | 0.334057 | 0.051749 |
| Tier 2 Bo5 | 2025 | 3-0 | 0.158621 | 0.128958 | 0.029663 | 0.171714 | 0.013093 |
| Tier 2 Bo5 | 2025 | 3-1 | 0.255172 | 0.185405 | 0.069768 | 0.163601 | 0.091571 |
| Tier 2 Bo5 | 2025 | 3-2 | 0.103448 | 0.181270 | 0.077822 | 0.160317 | 0.056869 |
| Tier 2 Bo5 | 2025 | 2-3 | 0.186207 | 0.183278 | 0.002929 | 0.161881 | 0.024326 |
| Tier 2 Bo5 | 2025 | 1-3 | 0.165517 | 0.189090 | 0.023573 | 0.166712 | 0.001194 |
| Tier 2 Bo5 | 2025 | 0-3 | 0.131034 | 0.132000 | 0.000965 | 0.175775 | 0.044741 |
| Tier 2 Bo5 | 2026 | 3-0 | 0.234783 | 0.137905 | 0.096878 | 0.183553 | 0.051229 |
| Tier 2 Bo5 | 2026 | 3-1 | 0.208696 | 0.196451 | 0.012245 | 0.173051 | 0.035644 |
| Tier 2 Bo5 | 2026 | 3-2 | 0.130435 | 0.188731 | 0.058296 | 0.166481 | 0.036046 |
| Tier 2 Bo5 | 2026 | 2-3 | 0.156522 | 0.180189 | 0.023667 | 0.159932 | 0.003410 |
| Tier 2 Bo5 | 2026 | 1-3 | 0.121739 | 0.178368 | 0.056628 | 0.158205 | 0.036465 |
| Tier 2 Bo5 | 2026 | 0-3 | 0.147826 | 0.118358 | 0.029468 | 0.158777 | 0.010951 |
| GC Bo3 | 2025 | 2-0 | 0.411298 | 0.318604 | 0.092695 | 0.415072 | 0.003774 |
| GC Bo3 | 2025 | 2-1 | 0.171457 | 0.228021 | 0.056564 | 0.131552 | 0.039904 |
| GC Bo3 | 2025 | 1-2 | 0.128840 | 0.205264 | 0.076424 | 0.120994 | 0.007846 |
| GC Bo3 | 2025 | 0-2 | 0.288404 | 0.248111 | 0.040294 | 0.332381 | 0.043977 |
| GC Bo3 | 2026 | 2-0 | 0.468133 | 0.338011 | 0.130122 | 0.434399 | 0.033734 |
| GC Bo3 | 2026 | 2-1 | 0.147208 | 0.226251 | 0.079043 | 0.129864 | 0.017345 |
| GC Bo3 | 2026 | 1-2 | 0.124647 | 0.197938 | 0.073291 | 0.116798 | 0.007850 |
| GC Bo3 | 2026 | 0-2 | 0.260011 | 0.237800 | 0.022212 | 0.318940 | 0.058929 |

## Walkover and forfeit-looking evidence

The audit reads canonical metadata for all pool rows **before** production skip-unscored filtering (`match_sequence(skip_unscored=False)`), joined to `match` and distinct `match_map` IDs. It counts missing series scores, zero-zero/no-winner rows, absent map detail, linked source responses, and lexical markers in status/event_series/map_vetos/vlr_url. These overlapping categories do not affect eligibility or replay. No sweep is treated as a walkover.

The snapshot contains zero `api_response` rows/bodies, and zero linked source-response IDs. It has no dedicated walkover/forfeit field; every stored match status is `completed`. No archive or network was consulted. Thus **verified walkover counts are unavailable**, rather than zero. Absent map detail is pervasive in Tier 2 and GC and is coverage evidence only. Missing series scores and scoreless rows are not themselves proof of forfeits.

The one lexical marker is Tier 2 2023 match 278523: its stored URL is `https://www.vlr.gg/278523/hurricane-of-feathers-vs-forfeit-valorant-challengers-2023-portugal-open-water-qualifer-2-lf`. A read-only follow-up of canonical `match_team` shows the literal team name `/forfeit`, losing 1-2 to Hurricane Of Feathers. This is a team-name token, not a verified forfeit designation; no outcome-selected exclusion was run.

| Pool | Year | Canonical rows | Lexical marker | Missing series score | 0-0/no winner | No map detail | Linked response |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GC | 2022 | 1300 | 0 | 0 | 27 | 1300 | 0 |
| GC | 2023 | 2153 | 0 | 0 | 77 | 2153 | 0 |
| GC | 2024 | 2494 | 0 | 0 | 63 | 2494 | 0 |
| GC | 2025 | 3335 | 0 | 8 | 33 | 3335 | 0 |
| GC | 2026 | 2460 | 0 | 4 | 40 | 2460 | 0 |
| Tier 1 | 2021 | 6709 | 0 | 0 | 0 | 6 | 0 |
| Tier 1 | 2022 | 3527 | 0 | 1 | 8 | 9 | 0 |
| Tier 1 | 2023 | 333 | 0 | 0 | 0 | 0 | 0 |
| Tier 1 | 2024 | 436 | 0 | 0 | 0 | 0 | 0 |
| Tier 1 | 2025 | 504 | 0 | 0 | 0 | 0 | 0 |
| Tier 1 | 2026 | 1804 | 0 | 0 | 41 | 1176 | 0 |
| Tier 2 | 2022 | 271 | 0 | 0 | 16 | 271 | 0 |
| Tier 2 | 2023 | 3973 | 1 | 0 | 60 | 3973 | 0 |
| Tier 2 | 2024 | 4508 | 0 | 0 | 82 | 4508 | 0 |
| Tier 2 | 2025 | 2797 | 0 | 0 | 34 | 2797 | 0 |
| Tier 2 | 2026 | 5945 | 0 | 79 | 195 | 5945 | 0 |

## Verification and landing boundary

Targeted synthetic regression tests: 16 passed, including existing part 1 tests. Coverage includes future-label mutation, changed future replay signals with invariant tuning fit, direct refusal of future/unknown-year fit rows before reading labels, frozen-cell eligibility, manual paired-sign and loss/Brier/decomposition oracles, strict both-year t threshold and calibration veto, and both winner masses/Bo5 residual ratios. No unit test reads the snapshot.

Full checks run sequentially after the retained scoring invocation. Actual command output and timestamps are retained in the linked logs below. These are worker checks; fresh supervisor validation and independent planner-side QA are still required before supported merge. No agents or reviewer models were invoked.

| Check | Completed result | Output |
| --- | --- | --- |
| `python -m pytest -q -p no:cacheprovider` (/work) | Exit 0 | [pytest](2026-12-08-exact-score-pytest.txt) |
| `npm test --silent` (/work/web) | Exit 0 | [web-test](2026-12-08-exact-score-web-test.txt) |
| `npx tsc -b --noEmit` (/work/web) | Exit 0 | [web-typecheck](2026-12-08-exact-score-web-typecheck.txt) |
| `npm run -s check` (/work) | Exit 1 | [server-check](2026-12-08-exact-score-server-check.txt) |
| `python /opt/proj/checks/forecast_identity.py` (/work) | Exit 2 | [forecast-identity](2026-12-08-exact-score-forecast-identity.txt) |

`SWE_REPORT` and `SWE_CHECKPOINT` were absent from the worker environment. Fallback delivery files are `/tmp/j1208-6d3b80-report.json` and `/tmp/j1208-6d3b80-checkpoint.txt`, outside the repository. No commit was made.
