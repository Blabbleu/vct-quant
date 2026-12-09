# A15 LATAM Kickoff feeder audit

Base: `8679af32076a8705868b3e7a786bc882a5dac7f9`. Owner receipt: `0e1f24d0787347978804f0bcf06767e3`. The supplied verified VLR event 3188 page identifies the winner's Kickoff entry and runner-up's Last Chance entry; no network was accessed. Only that exact title is changed; the global title-season override remains disabled.

## Snapshot comparison

This is an offline worker snapshot, not proof of current live state. Both sides used independent copies of the same DuckDB and parquets under `/tmp/a15/{base,candidate}`. The base classifier was copied before editing. On the candidate copy only, event 3188's stored tier was set to 2 to simulate reclassification; no scheduled update or log append was run. Neither the classifier, normalizer nor forecast/ranking replay used here reads the wall clock; both sides used identical scheduled timestamps from the same files. The supervisor identity check separately uses the unchanged snapshot and its own volatile-field handling.

- All 2,330 stored event titles were classified under each of `None`, `2026`, and `2027`: only event 3188 changed, 1 to 2, for each argument.
- The latest raw upcoming feed was `match_upcoming_20261209T141542Z.json`. Normalizing it afresh produced base IDs `[798650]`, candidate IDs `[]`. The cached upcoming parquet also contains only 798650; it is not treated as regenerated evidence. Its recomputed forecast on identical cached input remains identical, as the separate identity check also confirms.
- Both sides' Tier-1 match-sequence membership contains 13,263 IDs and is identical. Independently querying completed status and stored Tier 1 yields 13,313 IDs on each side, zero added and zero removed. Event 3188 has no stored matches.
- All 678 computed ranking records are identical. Latest-feed forecasts contain one base fixture and no candidate fixtures; there are no other forecasts in this latest-feed snapshot to compare, so preservation of other regenerated forecasts is vacuous. Cached-input forecast records are identical.
- Both prediction-log copies and the original have SHA-256 `93ab5e2147b9df7eb9ecc08df2966459001a5b27ce677fc902446bf578cf02d0`: all existing log bytes and values are preserved. This does not simulate a future scheduled refresh, logging, or grading.
- One of 1,448 archived upcoming-feed files, `match_upcoming_20260929T041520Z.json`, is invalid JSON; its contents cannot be audited as a feed. No claim is made about unavailable, live, or future data.

No merge or deployment is authorized by this worker result. Planner must review this exact candidate and complete evidence, obtain fresh required supervisor checks and independent gpt-6.1-sol APPROVE, and only then consider conditional landing. Applicable post-merge verification and observation of an existing scheduled refresh remain outstanding.

## Audit reproduction and output

The scratch scripts below were executed sequentially, after copying the base classifier before implementation:

```sh
mkdir -p /tmp/a15/{base,candidate}/data/processed
for side in base candidate; do
  cp data/vct.duckdb /tmp/a15/$side/data/
  cp data/processed/{upcoming_tier1,prediction_log}.parquet /tmp/a15/$side/data/processed/
  cp -r config /tmp/a15/$side/
done
for side in base candidate; do
  SIDE=$side VCT_QUANT_ROOT=/tmp/a15/$side PYTHONPATH=/work/src python /tmp/a15/audit.py
done
PYTHONPATH=src python /tmp/a15/feeds.py
```

Both audit runs exited 0. Base and candidate JSON outputs were compared field by field, with full ranking and forecast records compared as values and membership compared as complete ID lists. Summary and supplemental year/completed queries:

```
event_count BASE 2330 CANDIDATE (equal)
event_classifier_diffs BASE [[3188, 'VCT 2027: America Kickoff - LATAM Final', 1, 2]] CANDIDATE (equal)
event_3188 BASE [[3188, 'VCT 2027: America Kickoff - LATAM Final', 1]] CANDIDATE [[3188, 'VCT 2027: America Kickoff - LATAM Final', 2]]
feed_count BASE 1448 CANDIDATE (equal)
feed_classifier_diffs BASE [['https://www.vlr.gg/798650/9z-globant-vs-leones-vct-2027-america-kickoff-latam-final-gf', 'VCT 2027: America Kickoff - LATAM Final', '1', '2', 4]] CANDIDATE (equal)
feed_errors BASE [['/work/data/raw/vlrgg/match_upcoming_20260929T041520Z.json', 'Expecting value: line 1 column 1 (char 0)']] CANDIDATE (equal)
latest_feed BASE /work/data/raw/vlrgg/match_upcoming_20261209T141542Z.json CANDIDATE (equal)
fixture_ids BASE [798650] CANDIDATE []
cached_ids BASE [798650] CANDIDATE (equal)
history_tier1_ids counts 13263 13263 equal True
rankings counts 678 678 equal True
predictions counts 1 0 equal False
cached_predictions counts 1 1 equal True
log_sha256 BASE 93ab5e2147b9df7eb9ecc08df2966459001a5b27ce677fc902446bf578cf02d0 CANDIDATE (equal)
classifier differences year None [(3188, 'VCT 2027: America Kickoff - LATAM Final', 1, 2)]
classifier differences year 2026 [(3188, 'VCT 2027: America Kickoff - LATAM Final', 1, 2)]
classifier differences year 2027 [(3188, 'VCT 2027: America Kickoff - LATAM Final', 1, 2)]
completed tier 1 count 13313 13313 removed [] added []
```

`/tmp/a15/audit.py`:
```python
import glob, hashlib, importlib.util, json, os
from pathlib import Path
import duckdb
import pandas as pd
from vct_quant.etl import events, normalize
from vct_quant.features.build import match_sequence, current_rankings, predict_upcoming

side = os.environ['SIDE']
spec = importlib.util.spec_from_file_location('base_events', '/tmp/a15/events-base.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
root = Path(os.environ['VCT_QUANT_ROOT'])
db = root / 'data/vct.duckdb'
con = duckdb.connect(str(db))
if side == 'candidate':
    con.execute('UPDATE event SET tier=2 WHERE event_id=3188')
records = con.execute('SELECT event_id,name,tier FROM event ORDER BY event_id').fetchall()
if side == 'base':
    normalize.competition_tier = base.competition_tier
changes = [(event_id, name, base.competition_tier(name), events.competition_tier(name)) for event_id, name, tier in records if base.competition_tier(name) != events.competition_tier(name)]
feed_paths = sorted(glob.glob('/work/data/raw/vlrgg/match_upcoming*.json'))
feed_diffs = {}
invalid = []
for path in feed_paths:
    try:
        payload = json.loads(Path(path).read_text())
        rows = payload.get('data', {}).get('segments', [])
        for row in rows:
            year = pd.to_datetime(row.get('unix_timestamp'), utc=True, errors='coerce')
            year = year.year if pd.notna(year) else None
            name = row.get('match_event')
            old, new = base.competition_tier(name, year), events.competition_tier(name, year)
            if old != new:
                key = (str(row.get('match_page')), str(name), str(old), str(new))
                feed_diffs[key] = feed_diffs.get(key, 0) + 1
    except Exception as exc:
        invalid.append((path, str(exc)))
latest = json.loads(Path(feed_paths[-1]).read_text())
fixtures = normalize.official_upcoming(latest, con)
cache = pd.read_parquet(root / 'data/processed/upcoming_tier1.parquet')
inputs = ['match_id','scheduled_at','tier','event_id','event_name','event_series','best_of','team_a_id','team_a_key','team_a_name','team_b_id','team_b_key','team_b_name','vlr_url']
con.close()
history = match_sequence()
ranking = current_rankings(history)
pred = predict_upcoming(fixtures) if not fixtures.empty else fixtures
cached_pred = predict_upcoming(cache[[column for column in inputs if column in cache]])
out = {'event_count': len(records), 'event_classifier_diffs': changes,
       'event_3188': [row for row in records if row[0] == 3188],
       'feed_count': len(feed_paths), 'feed_classifier_diffs': [[*key, count] for key,count in sorted(feed_diffs.items())], 'feed_errors': invalid,
       'latest_feed': feed_paths[-1], 'fixture_ids': fixtures.match_id.tolist(),
       'cached_ids': cache.match_id.tolist(),
       'history_tier1_ids': history.loc[history.tier.eq(1), 'match_id'].tolist(),
       'rankings': json.loads(ranking.to_json(orient='records', double_precision=15)),
       'predictions': json.loads(pred.to_json(orient='records', date_format='iso', double_precision=15)),
       'cached_predictions': json.loads(cached_pred.to_json(orient='records', date_format='iso', double_precision=15)),
       'log_sha256': hashlib.sha256((root / 'data/processed/prediction_log.parquet').read_bytes()).hexdigest()}
(Path('/tmp/a15') / (side + '.json')).write_text(json.dumps(out, default=str))
```

`/tmp/a15/feeds.py`:

Feed regeneration output (common fixture rows compared in full):
```
normalized feeds 1447
changes [('match_upcoming_20261209T101542Z.json', [np.int64(798650)], []), ('match_upcoming_20261209T111543Z.json', [np.int64(798650)], []), ('match_upcoming_20261209T121543Z.json', [np.int64(798650)], []), ('match_upcoming_20261209T141542Z.json', [np.int64(798650)], [])]
errors [('match_upcoming_20260929T041520Z.json', "JSONDecodeError('Expecting value: line 1 column 1 (char 0)')")]
exit=0
```

```python
import glob, importlib.util, json
from pathlib import Path
import duckdb
from vct_quant.etl import events, normalize
spec = importlib.util.spec_from_file_location('base_events', '/tmp/a15/events-base.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
con = duckdb.connect('/tmp/a15/base/data/vct.duckdb', read_only=True)
changes, errors = [], []
count = 0
for path in sorted(glob.glob('/work/data/raw/vlrgg/match_upcoming*.json')):
    try:
        payload = json.loads(Path(path).read_text())
        normalize.competition_tier = base.competition_tier
        old = normalize.official_upcoming(payload, con)
        normalize.competition_tier = events.competition_tier
        new = normalize.official_upcoming(payload, con)
        old_ids, new_ids = set(old.match_id), set(new.match_id)
        if old_ids != new_ids:
            changes.append((Path(path).name, sorted(old_ids-new_ids), sorted(new_ids-old_ids)))
        common = sorted(old_ids & new_ids)
        if common:
            assert old.set_index('match_id').loc[common].equals(new.set_index('match_id').loc[common])
        count += 1
    except Exception as exc:
        errors.append((Path(path).name, repr(exc)))
print('normalized feeds', count)
print('changes', changes)
print('errors', errors)
```


## Targeted semantic red and green

Identical command before and after the classifier change: `PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/test_upcoming.py -k 'latam_final'`. `PYTHONPATH` is explicit because the supplied venv does not have this checkout installed.

Baseline:
```
FFF.F                                                                    [100%]
=================================== FAILURES ===================================
______________________ test_latam_final_feeder_tier[None] ______________________

year = None

    @pytest.mark.parametrize("year", [None, 2026, 2027])
    def test_latam_final_feeder_tier(year):
>       assert events.competition_tier("  VCT 2027: America Kickoff - LATAM Final  ", year) == 2
E       AssertionError: assert 1 == 2
E        +  where 1 = <function competition_tier at 0x7b73315eae80>('  VCT 2027: America Kickoff - LATAM Final  ', None)
E        +    where <function competition_tier at 0x7b73315eae80> = events.competition_tier

tests/test_upcoming.py:23: AssertionError
______________________ test_latam_final_feeder_tier[2026] ______________________

year = 2026

    @pytest.mark.parametrize("year", [None, 2026, 2027])
    def test_latam_final_feeder_tier(year):
>       assert events.competition_tier("  VCT 2027: America Kickoff - LATAM Final  ", year) == 2
E       AssertionError: assert 1 == 2
E        +  where 1 = <function competition_tier at 0x7b73315eae80>('  VCT 2027: America Kickoff - LATAM Final  ', 2026)
E        +    where <function competition_tier at 0x7b73315eae80> = events.competition_tier

tests/test_upcoming.py:23: AssertionError
______________________ test_latam_final_feeder_tier[2027] ______________________

year = 2027

    @pytest.mark.parametrize("year", [None, 2026, 2027])
    def test_latam_final_feeder_tier(year):
>       assert events.competition_tier("  VCT 2027: America Kickoff - LATAM Final  ", year) == 2
E       AssertionError: assert 1 == 2
E        +  where 1 = <function competition_tier at 0x7b73315eae80>('  VCT 2027: America Kickoff - LATAM Final  ', 2027)
E        +    where <function competition_tier at 0x7b73315eae80> = events.competition_tier

tests/test_upcoming.py:23: AssertionError
_____________ test_latam_final_excluded_from_upcoming_and_details ______________

    def test_latam_final_excluded_from_upcoming_and_details():
        title = "VCT 2027: America Kickoff - LATAM Final"
        con = duckdb.connect()
        con.execute("CREATE TABLE team (team_id BIGINT, name TEXT)")
        con.execute("CREATE TABLE match_team (team_id BIGINT, team_name TEXT)")
        con.execute("CREATE TABLE event (event_id BIGINT, name TEXT, tier SMALLINT)")
        con.execute("INSERT INTO event VALUES (3188, ?, 1)", [title])
        rows = [{"team1": "9z Globant", "team2": "LEONES", "match_event": event,
                 "match_series": "Final", "unix_timestamp": "2026-12-20 09:00:00",
                 "match_page": f"{match_id}/fixture", "time_until_match": "1h"}
                for match_id, event in [(798650, title), (999002, "VCT 2027: America Kickoff"),
                                        (999003, "Game Changers 2027: Americas")]]
        out = official_upcoming({"data": {"segments": rows}}, con)
>       assert out.match_id.tolist() == [999002, 999003]
E       assert [798650, 999002, 999003] == [999002, 999003]
E         
E         At index 0 diff: 798650 != 999002
E         Left contains one more item: 999003
E         Use -v to get more diff

tests/test_upcoming.py:48: AssertionError
=========================== short test summary info ============================
FAILED tests/test_upcoming.py::test_latam_final_feeder_tier[None] - Assertion...
FAILED tests/test_upcoming.py::test_latam_final_feeder_tier[2026] - Assertion...
FAILED tests/test_upcoming.py::test_latam_final_feeder_tier[2027] - Assertion...
FAILED tests/test_upcoming.py::test_latam_final_excluded_from_upcoming_and_details
4 failed, 1 passed, 18 deselected in 2.68s
exit=1
```

Candidate:
```
.....                                                                    [100%]
5 passed, 18 deselected in 0.58s
exit=0
```

## Fresh checks

All commands used `PYTHONPATH=src`; forecast identity also used `SWE_BASE_COMMIT=8679af32076a8705868b3e7a786bc882a5dac7f9` and Git safe-directory configuration for `/work`. The initial server-check failure is retained: this checkout has no `/work/.venv/bin/python`. Rerun uses the installed interpreter via the supported `PYTHON` setting. The identity check is informational and compares the unchanged cached input, not upcoming regeneration.

```
COMMAND: python -m pytest -q -p no:cacheprovider
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
........................................................................ [ 41%]
........................................................................ [ 50%]
........................................................................ [ 58%]
........................................................................ [ 67%]
........................................................................ [ 75%]
........................................................................ [ 83%]
........................................................................ [ 92%]
..................................................................       [100%]
858 passed in 19.38s
EXIT: 0
COMMAND: cd web && npm test --silent
✔ maps the complete 14-match schedule and keeps every inferred edge unconfirmed (2.203086ms)
✔ retains named scheduled sides and verified results, with scores in payload side order (0.57963ms)
✔ keeps unnamed, null probability, and explicitly unverified results unresolved (0.341922ms)
✔ does not draw edges through missing source or destination slots (0.236573ms)
✔ keeps only valid forecast flows and uses strict favourite comparison (0.299227ms)
✔ reports slots absent from the known topology instead of inventing nodes (1.103432ms)
✔ splits progression edges (drawn) from loser drop-ins (labels only) (0.327303ms)
✔ BracketMini renders distinct completed and unpublished empty states (1152.698421ms)
✔ empty MatchesView and UpNext retain results and describe only the cached slate (664.128197ms)
✔ Home renders loading, error, and successful empty cache distinctly (314.543994ms)
✔ empty UpNext describes the cached slate and links to matches (92.724286ms)
✔ opening section copy reports no played matches (1.500792ms)
✔ opening section copy reports partial results (0.206494ms)
✔ opening section copy reports a complete set of results (0.188605ms)
✔ an unverified result is not counted as played (0.145792ms)
✔ projection copy preserves pre-final wording exactly (1.35567ms)
✔ projection copy uses singular wording for one recorded opening result (0.296987ms)
✔ completed playoff copy drops projections and repeated completion notes (0.214547ms)
✔ championOf returns verified Grand Final winner with winner-first positional scores (0.890468ms)
✔ championOf rejects absent, unverified, or inconsistent Grand Final results (0.266454ms)
✔ slotBasis safely reads observed and precedent routing by stringified match ID (0.197524ms)
✔ isPrecedentProjection requires an unnamed unplayed slot, a candidate, and precedent basis (0.366464ms)
✔ isEliminated is true only when title probability is zero (0.181387ms)
✔ merges oriented candidates into unordered pairs and reweights p_a (1.184162ms)
✔ sorts merged candidates by pairing probability (0.329876ms)
✔ missing candidates and withheld projections are safe (0.202281ms)
✔ routing chip reflects published projection availability (0.186686ms)
✔ title table validates probabilities, defaults reach values, and sorts deterministically (0.278998ms)
✔ title table keeps teams with absent or null reach data and reads long keys and aliases (0.242776ms)
✔ verified final renders only champion and runner-up in winner-first result order (787.805615ms)
✔ unverified and unfinished finals retain projected title odds without asserting placements (169.177345ms)
✔ finalStandingsOf returns null when verified winner has no runner-up side (18.282414ms)
✔ UTC formatters treat zoneless ISO timestamps as UTC (1.62524ms)
✔ played date is stable across viewer time zones (1920.043096ms)
✔ UTC formatters use their null fallback for invalid input (0.3088ms)
✔ bracket kickoffs and round days stay UTC across viewer time zones (202.206709ms)
✔ stage spans stay UTC across viewer time zones (193.799645ms)
✔ local short kickoffs follow the viewer time zone and parse zoneless UTC (196.715447ms)
✔ bracket malformed and null starts fall back or are ignored while retaining Bo labels (0.306166ms)
✔ relative times rounded to zero minutes say now (0.205163ms)
✔ wide live-like quote preserves delta without an edge classification (1.122661ms)
✔ liquidity boundary requires 1000 volume at a 0.10 spread (0.862028ms)
✔ spread above the threshold is wide (0.152123ms)
✔ trusted gaps classify BIG GAP and AGREE at their boundaries (0.220999ms)
✔ missing volume is untrusted and missing market stays no-price (0.157681ms)
✔ missing market has the no-price state (0.147431ms)
✔ home headline and lede describe the empty cached slate (1.174509ms)
✔ Tier 1-only home copy remains exact (0.834728ms)
✔ Home selects its headline copy from fixture availability (5.754853ms)
✔ home names only the tiers in the slate and headlines the earliest fixture tier (9.420568ms)
✔ home empty state describes the cached slate (0.169556ms)
✔ empty fixture tier copy does not invent Tier 1 (0.132845ms)
✔ Champions quick link uses current playoffs copy (2.060874ms)
✔ Matches derives tier labels from the displayed fixture selection (0.804264ms)
✔ market quotes render liquidity status and subdued styling (423.548556ms)
✔ movement chart caption matches the favourite orientation and explains logged dots (1.383098ms)
✔ MatchCenter builds the movement caption from raw Team A probability p (7.550075ms)
✔ match 753448: favourite T1 with model 62.0 and market 53.5 gives a +8.5 gap on the T1 side (1.19355ms)
✔ the gap flips sign with the side, magnitude unchanged (0.239857ms)
✔ no market means no market and no gap (0.146978ms)
✔ favourite is team A at exactly 50% (0.149934ms)
✔ spreadLabels keeps labels at least the gap apart and inside bounds (1.022486ms)
✔ spreadLabels preserves which label is which (0.266301ms)
✔ selection falls back to all when an event disappears from a refreshed slate (1.651199ms)
✔ selection recovers to all when the refreshed slate is empty (0.569238ms)
✔ selection preserves an event that remains in the refreshed slate (0.608697ms)
✔ stage names are split and shortened so the card header never truncates them (0.606725ms)
✔ countdown formats days, hours and minutes, and reports passed or unknown times (0.402973ms)
✔ groupByDay keeps order and groups on the formatted day label (0.658867ms)
✔ eventContext reports the soonest event, its stages, size and days (10.318552ms)
✔ pickHit compares the model's side (>= 50%) with the verified winner (1.73752ms)
✔ justFinished uses the current 48-hour window without padding (0.591116ms)
✔ justFinished includes the exact 48-hour boundary and excludes one millisecond older (0.292749ms)
✔ biggestMisses lists only wrong picks, worst log loss first (0.218441ms)
✔ stageTimeline orders the feed's stages by date, merges matches and marks current/past (1.574822ms)
✔ stageTimeline includes completed openers with a played date (0.234506ms)
✔ nextPlayoffSeries filters played, unverified and unnamed slots, then sorts and limits (0.577502ms)
✔ nextPlayoffSeries falls back to opening sorted as the pre-draw slate (0.174715ms)
✔ opening fallback excludes completed, unnamed and unverified slots (0.198694ms)
✔ completed bracket needs opening and schedule results including a verified Grand Final (0.939168ms)
✔ JustFinished renders only recent verified cards (426.63536ms)
✔ JustFinished gives the honest empty state when only old verified rows exist (138.084636ms)
✔ JustFinished keeps the no graded matches copy for unverified-only rows (93.678823ms)
✔ JustFinished renders loading and error states (113.415862ms)
✔ Matches page wires its results state into JustFinished (0.476607ms)
✔ Matches page renders the extracted MatchesView (0.198779ms)
✔ isChampionsEvent matches only canonical Valorant Champions titles (30.377018ms)
✔ GC hero uses tier 3 facts without Champions timeline or bracket (170.103926ms)
✔ GC hero omits Champions timeline and bracket loading markup (142.823321ms)
✔ real Champions event retains tier, timeline and bracket (172.666988ms)
✔ all-event hero follows the next event for GC and Champions fixtures (263.259954ms)
✔ reads the Tier 1 record from the string-keyed by_tier map (0.890905ms)
✔ an in-flight /api/results fetch is loading, not 'no graded matches' (0.176013ms)
✔ a failed fetch is an error, not an empty record (0.711146ms)
✔ empty only when the tier truly has no verified rows (0.175046ms)
✔ October fixture 777946 is not presented as live in December (543.328288ms)
✔ scheduled time components agree at future, boundary and unknown times (571.728686ms)
✔ MatchCenter ticks before early returns and preserves the completed result branch (0.435457ms)
✔ loadSearch fetches the trimmed query URL with its abort signal and returns valid results (1.376087ms)
✔ loadSearch reports the temporary unavailable message for 503 (0.572135ms)
✔ loadSearch includes the status for other HTTP errors (0.249382ms)
✔ loadSearch rejects an invalid response body (0.212827ms)
✔ isAbortError recognizes AbortError and rejects ordinary errors (0.187298ms)
✔ linkPath allows same-origin paths and rejects external, new-tab, and absent anchors (0.16626ms)
✔ search URL trims, encodes and carries the limit (0.936375ms)
✔ validates the response shape (0.173518ms)
✔ keyboard targets are teams then players; events are not openable (0.890521ms)
✔ Up/Down move the active row and wrap (0.1848ms)
✔ shortcuts: / outside fields, Ctrl/Cmd+K anywhere (0.325248ms)
✔ overlay open state lives in history state and is removable (0.24265ms)
✔ first load reports loading, then data; a fresh remount does not refetch (2.033205ms)
✔ stale entries show cached data at once while revalidating (no loading flag) (0.383868ms)
✔ concurrent identical loads share one request (4.922557ms)
✔ a failed first load surfaces the error; the next load retries (0.48515ms)
✔ a failed background revalidation keeps the last good data (0.325058ms)
✔ forced load (Recheck) reports loading and surfaces errors but keeps data (0.253211ms)
✔ maxAge 0 revalidates on every load (ops), maxAge default respects freshMs (0.176769ms)
✔ null (404) is a cached answer, not an error (0.253321ms)
✔ bounded: old unwatched entries are evicted, watched ones are kept (0.409838ms)
✔ invalidate forces the next load to refetch; prefetch never throws (3.765257ms)
✔ route plans cover what each page fetches (0.659871ms)
✔ denied storage reads do not prevent import or theme resolution (42.749346ms)
✔ denied getItem falls back to system and explicit choice survives denied writes and OS changes (1.949571ms)
✔ normal storage persists a selection and saved preference wins over OS changes (1.481951ms)
✔ trusted quote uses inclusive spread and volume boundaries (0.859742ms)
✔ liquid delegates to the shared trusted quote rule (0.163841ms)
✔ gap presentation uses the shared trusted quote rule (0.191253ms)
ℹ tests 127
ℹ suites 0
ℹ pass 127
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 14908.896617
EXIT: 0
COMMAND: cd web && npx tsc -b --noEmit
EXIT: 0
COMMAND: npm run -s check
  Match Center selection prefers upcoming, falls back to logged results, and propagates failures
  search query matches names, accents, team labels and IDs with relevance-ranked bounded results
  dashboard subprocess timeout is bounded and rejects
  snapshot cache update race retries and caches the new payload
  production snapshot invalidates on parquet and WAL changes and reuses unchanged inputs
  identical dynamic lookups share only in-flight work
  zero-queue dynamic lookup mode rejects only while saturated
  bounded lookup scheduler rejects invalid capacity configuration
  failed dynamic lookups are shared, then retried on a later request
  failed bounded dynamic lookups release capacity, clean up, and retry
  distinct dynamic lookups have bounded concurrency and queueing
  bounded lookups use two active slots and refill one freed slot
[500] /api/snapshot: spawn /work/.venv/bin/python ENOENT
/api/snapshot answered 500

500 !== 200

EXIT: 1
COMMAND: python /opt/proj/checks/forecast_identity.py
forecast identity OK vs base 8679af32076a: 1 recomputed upcoming fixtures, 24 rankings, backtest, 1 dashboard fixtures identical
EXIT: 0
COMMAND: PYTHON=/opt/proj/venv/bin/python npm run -s check
  Match Center selection prefers upcoming, falls back to logged results, and propagates failures
  search query matches names, accents, team labels and IDs with relevance-ranked bounded results
  dashboard subprocess timeout is bounded and rejects
  snapshot cache update race retries and caches the new payload
  production snapshot invalidates on parquet and WAL changes and reuses unchanged inputs
  identical dynamic lookups share only in-flight work
  zero-queue dynamic lookup mode rejects only while saturated
  bounded lookup scheduler rejects invalid capacity configuration
  failed dynamic lookups are shared, then retried on a later request
  failed bounded dynamic lookups release capacity, clean up, and retry
  distinct dynamic lookups have bounded concurrency and queueing
  bounded lookups use two active slots and refill one freed slot
  /api/snapshot ok
  /api/fixtures ok
  /api/backtest ok
  /api/live ok
  /api/rankings ok
  /api/ledger ok
  /api/health ok
  /api/search 4358 teams, 13648 players, 515 events; filtered query passed
  /api/results 49 finished logged fixtures ok
  /api/match/:id movement and unknown IDs ok
  /api/team/:id identity and unknown IDs ok
  /api/player/:id exact identity and unknown IDs ok
  /api/champions/2766 playoffs: 4 opening matchups, 10 TBD slots ok
  /api/champions/2766 source-pinned group status ok
  /api/paper-ledger frozen entries ok
  /api/team/12784 logged results agree with /api/results ok
  /api/ops matchday unknown ok
  page routes serve the app shell
  /legacy serves the original single-file desk
  /logos only serves contained numeric image files
  /agents only serves contained lowercase PNG icons
  /players only serves contained numeric image files
  unknown API/asset 404, traversal blocked, read-only 405 and HEAD semantics ok
all checks passed
  cache hit returns the same body without a second computation
  python runner spawns once for repeated reads; errors and bad JSON reject
[python] Champions status aborted (terminate called without an active exception); retrying once
[python] Champions status aborted (terminate called without an active exception); retrying once
  python aborts (terminate/SIGABRT) are retried once; other failures are not
  input mtime/size change invalidates (stale served, background refresh swaps it in)
  TTL ceiling refreshes unchanged inputs; over-stale entries are not served
  concurrent identical requests coalesce into one computation
  failed refresh keeps the last good body, backs off, then recovers
  LRU keeps at most max entries and evicts the least recently used
  process limiter caps concurrency and preserves order
  warmer runs at start and after changed inputs settle; failures never throw
  warm-up team selection: fixtures, top 20 rankings and Champions entrants, unique and bounded
  HTTP: cached python endpoints answer hit, ETag, 304 and weak-ETag 304
api cache checks passed
EXIT: 0
```
