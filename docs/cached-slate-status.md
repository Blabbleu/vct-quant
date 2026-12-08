# Cached slate status: worker evidence

Base: `cd88437c20947ce3f0cf2c5994d123af44ce1f3c`. This is a fresh-base replacement, not inherited candidate QA. The following are worker checks, not fresh supervisor checks, independent Sol QA, a merge, or a host deployment.

## Red/green regression

Before production edits, an untouched archive of the exact base was prepared with the existing dependencies, and only the two test files were copied in:

```sh
mkdir -p /tmp/j1208-base
git -c safe.directory=/work archive cd88437c20947ce3f0cf2c5994d123af44ce1f3c | tar -x -C /tmp/j1208-base
ln -s /opt/proj/web/node_modules /tmp/j1208-base/web/node_modules
cp web/test/homeCopy.test.mjs web/test/cachedSlateRendering.test.mjs /tmp/j1208-base/web/test/
cd /tmp/j1208-base/web
node --experimental-strip-types --test test/homeCopy.test.mjs test/cachedSlateRendering.test.mjs
```

Completed red output (exit 1; assertion excerpts):

```text
✖ empty MatchesView and UpNext retain results and describe only the cached slate
✖ Home renders loading, error, and successful empty cache distinctly
✖ empty UpNext describes the cached slate and links to matches
✖ home headline and lede describe the empty cached slate
✖ home empty state describes the cached slate
ℹ tests 11
ℹ pass 6
ℹ fail 5
MatchesView: expected 2 occurrences of cached-slate line, actual 0
Home: expected /No cached fixtures/; actual headline The desk is between scheduled Tier 1 matches
UpNext: expected html.includes(line), actual false
homeHeadlineCopy: actual 'The desk is between scheduled Tier 1 matches', expected 'No cached fixtures'
homeEmptyLine: actual 'No Tier 1 match is scheduled yet. Forecasts resume when the next Tier 1 fixtures are published.', expected 'No upcoming fixtures are available in the current cached slate.'
```

After production edits, identical tests ran in the worktree:

```sh
cd /work/web
node --experimental-strip-types --test test/homeCopy.test.mjs test/cachedSlateRendering.test.mjs
```

Completed green output (exit 0):

```text
✔ empty MatchesView and UpNext retain results and describe only the cached slate
✔ Home renders loading, error, and successful empty cache distinctly
✔ empty UpNext describes the cached slate and links to matches
✔ home headline and lede describe the empty cached slate
✔ Tier 1-only home copy remains exact
✔ Home selects its headline copy from fixture availability
✔ home names only the tiers in the slate and headlines the earliest fixture tier
✔ home empty state describes the cached slate
✔ empty fixture tier copy does not invent Tier 1
✔ Champions quick link uses current playoffs copy
✔ Matches derives tier labels from the displayed fixture selection
ℹ tests 11
ℹ pass 11
ℹ fail 0
```

## Other worker checks

- `cd /work/web && npm test --silent`: 127 passed.
- `cd /work/web && npx tsc -b --noEmit`: passed.
- `cd /work/web && npm run build`: TypeScript passed; Vite could not create `/work/web/node_modules/.vite-temp` through the prelinked dependencies. `npx vite build --configLoader runner` passed instead.
- With `PATH=/opt/proj/venv/bin:$PATH`, `python -m pytest -q -p no:cacheprovider`: 840 passed.
- With that PATH, `PYTHON=/opt/proj/venv/bin/python` and `PYTHONPATH=/work/src`, `npm run -s check`: passed.
- With that environment, `SWE_BASE_COMMIT=cd88437c20947ce3f0cf2c5994d123af44ce1f3c` and Git safe-directory configured for `/work`, `python /opt/proj/checks/forecast_identity.py`: passed; 22 upcoming fixtures, 24 rankings, backtest and 7 dashboard fixtures identical.

Fresh supervisor checks and independent fresh Sol QA remain planner-side. A supported merge and actual successful host post-merge web rebuild are still required. No scheduled update or grading recovery is asserted; the read-only 05:41Z ops state describes the failed pre-merge 04:15Z run. Research exact-score part 2 remains queued.
