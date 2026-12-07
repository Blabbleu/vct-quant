# Upcoming safe-refresh replacement

This is an approval-gated replacement, not a production refresh. The read-only
2026-12-07 17:22 UTC audit of `http://127.0.0.1:3001/v2/match?q=upcoming`
reported 15 rows: 12 `VCT 2027: Pacific Kickoff - SEA Qualifier Playoffs`
and 3 `VCT 2027: Pacific Kickoff - Japan Qualifier`. This is a prior audit,
not a new live request. Absolute match pages fail the old URL validation;
fixing that alone would admit these amateur qualifiers as Tier 1. The combined
candidate validates pages and classifies this explicit-season regional family
as Tier 2; it leaves the title-season flag and LCQ behavior unchanged.

## Snapshot comparison

Against base `7a17278c068f993ff977e368bf74ae34daa52420`, a read-only
comparison of all 2,241 stored event IDs and titles found these changed rows
(ID, title, base tier, candidate tier):

| Year mode | Changed rows |
| --- | --- |
| omitted | [] |
| stored start year (None if missing) | [] |
| calendar 2026 | [] |
| calendar 2027 | [] |

Reproduce on the same snapshot: load base `src/vct_quant/etl/events.py` with
`importlib` from `git show` into a temporary file, import candidate
`competition_tier`, open `data/vct.duckdb` read-only, select
`event_id, name, start_date FROM event ORDER BY event_id`, and compare both
functions for each of the four year modes above, printing every differing ID,
title and tier pair. No stored rows are rewritten.

The fresh same-snapshot `/opt/proj/checks/forecast_identity.py` comparison
reported 22 recomputed upcoming fixtures, 24 rankings, backtest and 7 dashboard
fixtures identical. Cached/snapshot forecasts and unchanged stored titles do
not establish safety for the new feed: excluding its qualifiers is the intended
change, exercised by the nonempty mocked feed-through-normalizer regression.

## Landing and verification

Owner authorization A9 (receipt `e321c566b0ec46d9b5f45b00dc556c98`) covers
this scoped recovery but does not replace fresh supervisor checks and
independent Sol APPROVE, both mandatory before authorized landing. Do not merge
or manually run a production refresh as part of this candidate. After authorized
landing, verify only the next existing scheduled matchday update and grading:
check feed integrity and archived payloads, canonical URLs, exclusion of the
regional qualifiers, and retention of genuine Tier 1 and GC fixtures. No live
verification has been performed for this candidate.

## Missing unresolved-team detail recovery

The existing 2026-12-07 20:15Z scheduled matchday validated upcoming and
loaded event results, but both update attempts aborted fetching unresolved-team
match 791717: its detail endpoint returned HTTP 404. The planner independently
reproduced that response read-only. Neither upcoming materialization nor grading
was reached. This candidate handles only an HTTPError with a response status of
404 from an individual unresolved-team detail fetch: it warns with the match ID,
continues other targets, reports successful and unavailable counts, and loads
details if any fetch succeeded. Other errors still abort. Missing targets are not
marked harvested or blacklisted and must be retried on later updates.

An unresolved name may still start a separate 1500-rated history until its
identity can be resolved, so continuing is not evidence that ratings are correct.
After separately approved landing, verify read-only on an existing scheduled run
that the upcoming output was actually materialized and grading completed, as well
as the feed and fixture checks above. HTTP health or database mtime alone is not
proof of recovery; no live refresh or verification was performed here.

Offline evidence (commands run sequentially, base archive receives candidate test):

```sh
base=$(mktemp -d); git -c safe.directory=/work archive cd85c495fed4206741572c24c37a26bac0cd21c8 | tar -x -C "$base"; cp tests/test_cli.py "$base/tests/test_cli.py"; (cd "$base" && PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/test_cli.py::test_update_missing_detail_continues_and_retries)
# 1 failed: HTTPError on 791717
PYTHONPATH=/work/src python -m pytest -q -p no:cacheprovider tests/test_cli.py::test_update_missing_detail_continues_and_retries
# 1 passed
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/test_cli.py tests/test_matchday_health.py
# 30 passed
PYTHONPATH=/work/src python -m pytest -q -p no:cacheprovider
# 831 passed
PYTHONPATH=/work/src PYTHON=/opt/proj/venv/bin/python npm run -s check
# passed; default /work/.venv/bin/python was absent in this checkout
cd web && npm test --silent
# 121 passed
cd web && npx tsc -b --noEmit
# passed
SWE_BASE_COMMIT=cd85c495fed4206741572c24c37a26bac0cd21c8 GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0=/work python /opt/proj/checks/forecast_identity.py
# identical: 22 recomputed upcoming fixtures, 24 rankings, backtest, 7 dashboard fixtures
```
