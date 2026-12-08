# A14: prospective GC Bo3 exact-score shadow

Owner receipt `b1f77cbf59624c19b0ab0096c52bd635` authorizes additive logging only, on base `90a7210474b1`. Candidate C uses frozen theta `0.8527399250965219`, shifting shortest-score conditional log odds separately within each original winner mass. The primary series probability is the input, not the GC side-advantage shadow. Existing forecasts and promotion rules remain unchanged.

Activation is the first supported merged deployment; the first actual shadow `predicted_at` defines collection start. No historical backfill, rescoring, real-results scoring in this task, retuning, or automatic promotion is authorized. Collection logs only known GC tier 3 Bo3 pairings strictly before both their scheduled start and the earliest known kickoff across the existing log and current batch. A reschedule after the original kickoff cannot reopen eligibility. A separate future read-only grader may execute this plan.

The future analysis selects one last unambiguous strictly pre-start eligible prediction per match, with stable side identity and a verified legal completed Bo3 score. Forfeits are excluded; unknown walkovers cannot necessarily be identified and remain a limitation. Apply the earliest known kickoff gate. At the first 300 eligible graded matches, perform one planned analysis: paired multiclass log loss versus the same-row logged independent comparator, multiclass Brier, and sweep calibration gap. Descriptive success requires positive mean log-loss gain and paired t above two, with Brier and absolute sweep gap no worse; otherwise NOT PROVEN. Insufficient n is WAIT. No interim efficacy testing. Report calendar-year breakdown descriptively, acknowledging dependence and repeated historical selection.

The scalar columns `p_gc_c_2_0`, `p_gc_c_2_1`, `p_gc_c_1_2`, `p_gc_c_0_2` are the shadow; `p_gc_ind_2_0`, `p_gc_ind_2_1`, `p_gc_ind_1_2`, `p_gc_ind_0_2` are its same-row independent comparator. `p_gc_c_series_a` records the original series-win probability; `gc_c_theta` and `gc_c_version` identify the frozen protocol. Old rows remain null for these new fields.

## Verification evidence

With `/opt/proj/venv/bin` on PATH and `PYTHONPATH=/work/src`, the identical synthetic command `python -m pytest -q -p no:cacheprovider tests/test_gc_exact_score_shadow.py::test_prospective_shadow_is_appended` failed before implementation (exit 1, `KeyError: 'p_gc_c_series_a'`) and passed afterwards (exit 0, 1 passed). These are temporary synthetic parquet inputs, not real scoring.

Sequential worker checks: `python -m pytest -q -p no:cacheprovider` passed (853 tests); `cd web && npm test --silent` passed (127 tests); `cd web && npx tsc -b --noEmit` passed; `npm run -s check` passed with `PYTHON=/opt/proj/venv/bin/python`. Its first attempt failed because the default `/work/.venv/bin/python` was absent. `python /opt/proj/checks/forecast_identity.py` passed with `SWE_BASE_COMMIT` set to the base; the available snapshot had zero upcoming and dashboard fixtures, so identity covers 24 rankings and backtest but has no upcoming fixture comparison.

Delivery additionally requires exact diff review, all fresh supervisor checks, passing forecast identity, fresh independent Sol APPROVE, and applicable host post-merge verification. Worker completion is not delivery or activation.
