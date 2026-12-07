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
