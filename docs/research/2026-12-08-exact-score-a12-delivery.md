# A12 delivery

Restored the retained 19-file patch without rescoring and verified its patch digest and 14 original manifest hashes. All worker checks passed.

- `/opt/proj/venv/bin/python -m pytest -q -p no:cacheprovider tests/research/test_exact_score_dependence.py tests/research/test_exact_score_held_year.py -> exit 0`
- `/opt/proj/venv/bin/python -m pytest -q -p no:cacheprovider -> exit 0`
- `cd web && npm test --silent -> exit 0`
- `cd web && npx tsc -b --noEmit -> exit 0`
- `npm run -s check -> exit 0`
- `/opt/proj/venv/bin/python /opt/proj/checks/forecast_identity.py -> exit 0`

- Worker checks are not supervisor validation or QA; independent planner-side gpt-6.1-sol APPROVE, supervisor checks, supported merge and applicable host post-merge verification remain required.
- Historical numerical results are provisional; baseline is frozen raw-Elo conditional, not current live Tier-1 primary.
