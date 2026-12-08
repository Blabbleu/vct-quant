# Server smoke evidence

Base: `946eb08900bd081b9fc606a5d1cbf50164268404`, archived with `git archive` into `/tmp/j1208-base`; its `data` and `web/dist` were linked to the current worker snapshot. Candidate: `/work`, using the same snapshot. The interpreter and source path are explicit because the worker's default PATH does not expose Python.

Identical command in each directory:

```sh
PYTHONPATH=src PYTHON=/opt/proj/venv/bin/python npm run -s check
```

Archived base exit status: **1**. Relevant actual output:

```text
  /api/snapshot ok
  /api/fixtures ok
  /api/backtest ok
  /api/live ok
  /api/rankings ok
  /api/ledger ok
  /api/health ok
  /api/search 4358 teams, 13647 players, 515 events; filtered query passed
snapshot needs a fixture for the Match Center check
```

Candidate exit status: **0**. Relevant actual output:

```text
  /api/results 49 finished logged fixtures ok
  /api/match/:id movement and unknown IDs ok
  /api/team/:id identity and unknown IDs ok
  /api/player/:id exact identity and unknown IDs ok
  /api/champions/2766 source-pinned group status ok
  /api/paper-ledger frozen entries ok
  /api/ops matchday unknown ok
  page routes serve the app shell
  unknown API/asset 404, traversal blocked, read-only 405 and HEAD semantics ok
all checks passed
api cache checks passed
```
