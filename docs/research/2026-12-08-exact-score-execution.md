# Exact-score part 2 execution registration — 2026-12-08

Written before any real 2025/2026 outcome scoring in this continuation. The original registration and part 1 results remain unchanged.

Execute only Tier 1 Bo3, Tier 2 Bo3, Tier 2 Bo5 and GC Bo3. Exclude Tier 1 Bo5 and GC Bo5 from outcome scoring regardless of snapshot growth. Fit one theta per chosen cell on eligible years <=2024 with the existing bounded optimizer. Score that one candidate once per held year, 2025 and 2026 separately, with no refit. Use the unchanged part 1 load_snapshot full ordered replay, assert_elo_equality and filter_legal_scores. Conditional log loss is primary; report full log loss, sum-over-classes Brier, paired t, sweep rates/gaps and each legal-score gap; per-score gaps are descriptive. No alternate held-year variants or outcome-selected exclusions. This is the frozen raw-Elo conditional baseline; current Tier 1 live primary is the fast/slow ensemble since 1ec45a3. The already-consulted historical years are not a pristine prospective holdout. Qualifying evidence only warrants a later owner ask for a shadow exact-score column. No primary, ledger, go-live, deployment or scheduled matchday recovery is authorized.

## Original frozen part 2 rule (verbatim)

## Part 2 trial, fixed before any 2025 or 2026 outcome or loss was computed

**Hypothesis.** Dependence among maps changes the conditional sweep rate. Candidate C preserves each row's series win probability exactly. Conditional on either winner, take the independent-maps probability of the shortest score (2-0/0-2 for Bo3; 3-0/0-3 for Bo5), add a single shift θ to its log-odds, and multiply by that winner's series probability. For Bo5, split the remaining conditional mass between 3-1 and 3-2 in their independent-maps ratio. Use one θ per pool and format. Fit it by maximum likelihood on that cell's eligible rows through 2024, bounded to [-2, 2]. No parameter uses a test-year outcome.

Test 2025 and 2026 separately, on the identical eligible rows for C and independent maps, only for a pool/format cell with at least 100 eligible rows in **both** years. The primary metric is mean conditional exact-score log loss, equivalent to full exact-score log loss for this comparison because the series term cancels. Compute paired per-series t for independent-maps loss minus C loss in each year. Secondary descriptive metrics are multiclass Brier and per-score calibration gap. For each legal score, the per-score calibration gap is the absolute difference between mean predicted probability and observed frequency on the same rows; it never enters the verdict.

For a given pool, format, and test year, the predicted sweep rate is the mean over eligible rows of the model's total probability of a sweep (2-0 plus 0-2 for Bo3, 3-0 plus 0-3 for Bo5). The observed sweep rate is the share of those same rows that ended in a sweep. The sweep calibration gap is the absolute value of predicted minus observed. C and independent maps are always compared on the identical set of rows; “no larger” means C's gap is less than or equal to the independent-maps gap.

**Verdict rule:** WIN for a pool and format only if the paired t is above 2 in both 2025 and 2026 and the sweep calibration gap is no larger in both years; otherwise NOT PROVEN; a win only justifies an owner ask for a shadow exact-score column, never a direct change.

Expected eligible test counts, from score-legality filtering only:

| Pool | Format | 2025 n | 2026 n | Part 2 status |
| --- | --- | ---: | ---: | --- |
| Tier 1 | Bo3 | 468 | 588 | Qualifies |
| Tier 1 | Bo5 | 30 | 34 | Excluded: fewer than 100 in both years |
| Tier 2 | Bo3 | 2,276 | 2,809 | Qualifies |
| Tier 2 | Bo5 | 145 | 108 | Qualifies |
| GC | Bo3 | 2,018 | 1,755 | Qualifies |
| GC | Bo5 | 51 | 55 | Excluded: fewer than 100 in both years |

No test-year outcome or loss is calculated in part 1.


## Execution manifest (eligibility counts only)

```json
{
  "registered_at": "2026-12-08T06:08:05.672532+00:00",
  "database_sha256": "983f09f90321627c3d810996ca09723d1ee27cb9205f575ca32a1aa6f9c5f3d5",
  "original_sha256": "8c49af6860b0ca954d074633ca7841306d87e0759a70f89402ae0a4fb5b961c0",
  "part1_code_sha256": "baf1bf3b3123fdc88e58e9cffdd188a219987bde9f4f99b6a8c326d37723af33",
  "cells": [
    [
      "Tier 1",
      3
    ],
    [
      "Tier 2",
      3
    ],
    [
      "Tier 2",
      5
    ],
    [
      "GC",
      3
    ]
  ],
  "years": [
    2025,
    2026
  ],
  "counts": [
    {
      "pool": "Tier 1",
      "best_of": 3,
      "tuning_n": 9017,
      "2025": 468,
      "2026": 1200
    },
    {
      "pool": "Tier 1",
      "best_of": 5,
      "tuning_n": 222,
      "2025": 30,
      "2026": 50
    },
    {
      "pool": "Tier 2",
      "best_of": 3,
      "tuning_n": 6434,
      "2025": 2276,
      "2026": 4991
    },
    {
      "pool": "Tier 2",
      "best_of": 5,
      "tuning_n": 295,
      "2025": 145,
      "2026": 115
    },
    {
      "pool": "GC",
      "best_of": 3,
      "tuning_n": 4878,
      "2025": 2018,
      "2026": 1773
    },
    {
      "pool": "GC",
      "best_of": 5,
      "tuning_n": 135,
      "2025": 51,
      "2026": 58
    }
  ],
  "filter_counts": [
    {
      "pool": "GC",
      "year": 2022,
      "filter_reason": "eligible",
      "n": 602
    },
    {
      "pool": "GC",
      "year": 2022,
      "filter_reason": "other_format",
      "n": 671
    },
    {
      "pool": "GC",
      "year": 2023,
      "filter_reason": "eligible",
      "n": 2070
    },
    {
      "pool": "GC",
      "year": 2023,
      "filter_reason": "other_format",
      "n": 6
    },
    {
      "pool": "GC",
      "year": 2024,
      "filter_reason": "eligible",
      "n": 2341
    },
    {
      "pool": "GC",
      "year": 2024,
      "filter_reason": "other_format",
      "n": 90
    },
    {
      "pool": "GC",
      "year": 2025,
      "filter_reason": "eligible",
      "n": 2069
    },
    {
      "pool": "GC",
      "year": 2025,
      "filter_reason": "other_format",
      "n": 1225
    },
    {
      "pool": "GC",
      "year": 2026,
      "filter_reason": "eligible",
      "n": 1831
    },
    {
      "pool": "GC",
      "year": 2026,
      "filter_reason": "other_format",
      "n": 585
    },
    {
      "pool": "Tier 1",
      "year": 2021,
      "filter_reason": "draw_or_no_winner",
      "n": 1
    },
    {
      "pool": "Tier 1",
      "year": 2021,
      "filter_reason": "eligible",
      "n": 5016
    },
    {
      "pool": "Tier 1",
      "year": 2021,
      "filter_reason": "other_format",
      "n": 1692
    },
    {
      "pool": "Tier 1",
      "year": 2022,
      "filter_reason": "eligible",
      "n": 3458
    },
    {
      "pool": "Tier 1",
      "year": 2022,
      "filter_reason": "other_format",
      "n": 60
    },
    {
      "pool": "Tier 1",
      "year": 2023,
      "filter_reason": "eligible",
      "n": 331
    },
    {
      "pool": "Tier 1",
      "year": 2023,
      "filter_reason": "other_format",
      "n": 2
    },
    {
      "pool": "Tier 1",
      "year": 2024,
      "filter_reason": "eligible",
      "n": 434
    },
    {
      "pool": "Tier 1",
      "year": 2024,
      "filter_reason": "other_format",
      "n": 2
    },
    {
      "pool": "Tier 1",
      "year": 2025,
      "filter_reason": "eligible",
      "n": 498
    },
    {
      "pool": "Tier 1",
      "year": 2025,
      "filter_reason": "other_format",
      "n": 6
    },
    {
      "pool": "Tier 1",
      "year": 2026,
      "filter_reason": "eligible",
      "n": 1250
    },
    {
      "pool": "Tier 1",
      "year": 2026,
      "filter_reason": "other_format",
      "n": 513
    },
    {
      "pool": "Tier 2",
      "year": 2022,
      "filter_reason": "eligible",
      "n": 178
    },
    {
      "pool": "Tier 2",
      "year": 2022,
      "filter_reason": "other_format",
      "n": 77
    },
    {
      "pool": "Tier 2",
      "year": 2023,
      "filter_reason": "eligible",
      "n": 2813
    },
    {
      "pool": "Tier 2",
      "year": 2023,
      "filter_reason": "other_format",
      "n": 1100
    },
    {
      "pool": "Tier 2",
      "year": 2024,
      "filter_reason": "eligible",
      "n": 3738
    },
    {
      "pool": "Tier 2",
      "year": 2024,
      "filter_reason": "other_format",
      "n": 688
    },
    {
      "pool": "Tier 2",
      "year": 2025,
      "filter_reason": "eligible",
      "n": 2421
    },
    {
      "pool": "Tier 2",
      "year": 2025,
      "filter_reason": "other_format",
      "n": 342
    },
    {
      "pool": "Tier 2",
      "year": 2026,
      "filter_reason": "eligible",
      "n": 5106
    },
    {
      "pool": "Tier 2",
      "year": 2026,
      "filter_reason": "other_format",
      "n": 565
    }
  ]
}
```
