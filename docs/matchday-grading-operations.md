# Matchday grading operations

The source preflight and `vct update` are required. An update may be attempted
twice, with a 60-second pause after the first failure. Prediction grading is
also required after an update succeeds: if it fails, the run logs
`prediction grading failed; update succeeded` and exits nonzero. Do not retry
successful ingestion merely because grading failed. Agent icons, player photos,
and search index refreshes run only after successful grading; their failures
are logged and remain best effort.

## Offline regression evidence

On fresh base `66fb5af956290e6f19ed0db050fc973420190293`, the following
archives the base and overlays only the candidate test file. The test itself
copies the archived script into a scratch checkout and stubs all network,
update, grading, and refresh commands; it never runs the live script.

```sh
archive=$(mktemp -d)
git -c safe.directory=/work archive 66fb5af956290e6f19ed0db050fc973420190293 | tar -x -C "$archive"
cp tests/test_matchday_health.py "$archive/tests/test_matchday_health.py"
(cd "$archive" && python -m pytest -q -p no:cacheprovider tests/test_matchday_health.py::test_matchday_grading_failure_stops_after_successful_update)
```

Completed red output: `assert result.returncode != 0`, `AssertionError: assert
0 != 0`, `1 failed in 0.07s`. On the candidate, the same test command from
the checkout completed green: `1 passed in 0.05s`. It asserts the exact failure
log, one update, one grading call, no sleep or auxiliary calls, and a nonzero
shell status. The complete matchday health file reported `8 passed in 0.29s`.

## Sequential checks

Completed in this order on the candidate:

- `python -m pytest -q -p no:cacheprovider`: 835 passed in 9.35s.
- `cd web && npm test --silent`: 121 passed, 0 failed.
- `cd web && npx tsc -b --noEmit`: exit 0.
- `npm run -s check`: exit 0, all checks passed, using `PYTHON=/opt/proj/venv/bin/python` and `PYTHONPATH=/work/src` because this checkout has no `.venv` or installed project package. Without those settings the first two attempts failed respectively with missing `.venv/bin/python` and `ModuleNotFoundError`.
- `python /opt/proj/checks/forecast_identity.py`: exit 0 with `SWE_BASE_COMMIT=66fb5af956290e6f19ed0db050fc973420190293` and Git safe-directory environment set for `/work`; 22 upcoming fixtures, 24 rankings, backtest and 7 dashboard fixtures identical. An initial attempt without `SWE_BASE_COMMIT` exited 2.

No live verification or manual refresh was performed. Scheduled recovery
remains unverified until read-only inspection of an existing scheduled run.
Fresh independent Sol QA, supported landing, and post-merge verification remain
mandatory; the previous candidate's approval does not transfer.
