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

## Post-merge sandbox pipe race (e00268b)

The supported host post_merge run failed after 480 passes at
`test_matchday_grading_failure_stops_after_successful_update`: its log contained
the header, `{}`, `vlrggapi root healthy`, and `events feed unavailable; skipping
update`, not the grading-failure message. This is distinct from the previously
green independent supervisor checks and Sol QA; those did not establish that
this scheduling-sensitive fixture was reliable on the host.

In the disposable worker, an offline `git archive e00268b22a1f8f3f6db5c575ad7482eda312ac05`
was extracted to `/tmp/j1208-evidence`. A diagnostic-only copy of its test
fixture uses a FIFO to close the Python stub's stdin before releasing the curl
stub to write; a diagnostic-only copy of the archived shell captures Bash
`PIPESTATUS` immediately after the original pipeline. The archived production
logic and `pipefail` otherwise remain intact. The retained files
`/tmp/j1208-instrumented-test.py`, `/tmp/j1208-instrumented-matchday.sh`,
`/tmp/j1208-red.txt`, and `/tmp/j1208-green.txt` preserve the reproduction in
this worker. To repeat the red diagnostic there:

```sh
cp /tmp/j1208-instrumented-test.py /tmp/j1208-evidence/tests/test_matchday_health.py
cp /tmp/j1208-instrumented-matchday.sh /tmp/j1208-evidence/scripts/matchday.sh
cd /tmp/j1208-evidence
/opt/proj/venv/bin/python -m pytest -q -s -p no:cacheprovider tests/test_matchday_health.py::test_matchday_grading_failure_stops_after_successful_update
```

The completed red output recorded `curl=141 python=0`, shell status 1, root
healthy, and events unavailable; calls were root curl, events curl, and
`python scripts/check_vlrgg_feed.py`, with no update or grader. The test failed
on the missing grading message. This proves producer SIGPIPE under that forced
ordering, not a failed Python dispatch: the fixture intentionally intercepts the
checker command and exits successfully without opening the checker file. Thus a
missing copied checker does not explain this fixture's failure. The host log
matches this mechanism, but did not itself record pipeline statuses, so its
exact scheduling cannot be independently proven from that log alone.

The candidate drains stdin only for source-check invocations in both stubbed
fixtures, retaining command logging and all phase assertions. Its synchronized
regression starts the checker before producing a payload larger than a pipe
buffer, so an unread pipe cannot pass by scheduling luck. The negative tests
still copy and execute the real checker. The archived candidate run (restored
base script, candidate test file) reported `9 passed in 0.33s`. No production
shell or source preflight was changed. A minimal inherited environment run is
included below; environment differences remain a possible influence on host
scheduling, not evidence of a different demonstrated cause.

Final worker verification used `PATH=/opt/proj/venv/bin:$PATH`, sequentially:

```sh
cp tests/test_matchday_health.py /tmp/j1208-evidence/tests/test_matchday_health.py
git -c safe.directory=/work show e00268b22a1f8f3f6db5c575ad7482eda312ac05:scripts/matchday.sh > /tmp/j1208-evidence/scripts/matchday.sh
(cd /tmp/j1208-evidence && python -m pytest -q -p no:cacheprovider tests/test_matchday_health.py)
for run in $(seq 1 20); do python -m pytest -q -p no:cacheprovider tests/test_matchday_health.py || exit 1; done
env -i HOME="$HOME" PATH="$PATH" /opt/proj/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_matchday_health.py
export PYTHON=/opt/proj/venv/bin/python PYTHONPATH=/work/src SWE_BASE_COMMIT=e00268b22a1f8f3f6db5c575ad7482eda312ac05
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/work
python -m pytest -q -p no:cacheprovider
(cd web && npm test --silent)
(cd web && npx tsc -b --noEmit)
npm run -s check
python /opt/proj/checks/forecast_identity.py
```

The archived candidate reported `9 passed in 0.32s`; all 20 targeted runs
passed, as did the minimal environment run (`9 passed in 0.29s`). Full pytest
reported 836 passed; web tests, web typecheck, server check and forecast
identity exited 0. Forecast identity reported 22 upcoming fixtures, 24
rankings, backtest and 7 dashboard fixtures identical. This is worker evidence,
not fresh independent planner-side Sol QA or supported merge approval. No live
matchday, network call, manual refresh or recovery was performed; scheduled
update and grading verification remains pending.
