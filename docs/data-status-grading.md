# Grading failure diagnostics

This change is diagnostic-only: it classifies the matchday log and does not
change updates, grading, forecasts, or data. Only the exact stripped shell
line `prediction grading failed; update succeeded` makes a run fail, even
when the update fetched forecasts. Earlier counts and warnings are retained.

## Disposable worker regression

The untouched production source was archived from fresh base
`6f817c47530d22a38aaff69e2bf093ff5c194cbf`; only the new synthetic test
file was copied into the archive. Commands run before the production edit:

```sh
mkdir -p /tmp/j1208-base
git -c safe.directory=/work archive 6f817c47530d22a38aaff69e2bf093ff5c194cbf | tar -x -C /tmp/j1208-base
cp tests/test_ops_status.py /tmp/j1208-base/tests/test_ops_status.py
cd /tmp/j1208-base
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/test_ops_status.py -k 'grading_failure or optional_refresh_failures' --tb=short
```

Actual output (exit 1):

```text
FFF.                                                                     [100%]
=================================== FAILURES ===================================
__________ test_grading_failure_overrides_fetch_and_preserves_details __________
tests/test_ops_status.py:32: in test_grading_failure_overrides_fetch_and_preserves_details
    assert run["outcome"] == "failed"
E   AssertionError: assert 'ok' == 'failed'
E     - failed
E     + ok
______________ test_grading_failure_keeps_recent_success_and_age _______________
tests/test_ops_status.py:42: in test_grading_failure_keeps_recent_success_and_age
    assert summary["status"] == "degraded"
E   AssertionError: assert 'ok' == 'degraded'
E     - degraded
E     + ok
___________ test_grading_failure_with_old_or_absent_success_is_stale ___________
tests/test_ops_status.py:52: in test_grading_failure_with_old_or_absent_success_is_stale
    assert summary["status"] == "stale"
E   AssertionError: assert 'ok' == 'stale'
E     - stale
E     + ok
=========================== short test summary info ============================
FAILED tests/test_ops_status.py::test_grading_failure_overrides_fetch_and_preserves_details
FAILED tests/test_ops_status.py::test_grading_failure_keeps_recent_success_and_age
FAILED tests/test_ops_status.py::test_grading_failure_with_old_or_absent_success_is_stale
3 failed, 1 passed, 8 deselected in 0.37s
```

After the production edit, in `/work`:

```sh
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/test_ops_status.py -k 'grading_failure or optional_refresh_failures' --tb=short
```

Actual output (exit 0):

```text
....                                                                     [100%]
4 passed, 8 deselected in 0.33s
```

The disposable worker also ran the matchday shell regressions, full pytest,
web tests, web typecheck, server check, and forecast identity sequentially.
These worker results do not establish host recovery. Fresh supervisor checks
and independent planner-side Sol QA remain required before supported landing.
The next supported source-changing merge must run host `post_merge` pytest to
verify the previous host sandbox failure is repaired. A subsequent scheduled
update and grading run must also be verified separately; neither was run here.
