# Ledger regression evidence

The ordered expectation was extended before editing the production ledger. The same command was run from the repository root before and after that edit.

## Before production edit

```text
$ PYTHONPATH=src /opt/proj/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_dashboard_ledger.py::test_experiment_ledger_rows
F                                                                        [100%]
=================================== FAILURES ===================================
_________________________ test_experiment_ledger_rows __________________________

    def test_experiment_ledger_rows():
        keys = {"name", "holdout", "score", "verdict"}
        assert all(set(row) == keys for row in LEDGER)
        assert all(
            isinstance(value, str) and value.strip()
            for row in LEDGER
            for value in row.values()
        )
        names = [row["name"] for row in LEDGER]
        assert len(names) == len(set(names))
        assert all(row["verdict"] in {"shipped", "rejected", "not proven", "shadow"}
                   for row in LEDGER)
        assert len(LEDGER) >= 26
        assert LEDGER[0]["name"] == "Margin-aware Elo (map share, K=48)"
        assert LEDGER[14]["name"] == "Best-of-aware map Elo"
>       assert LEDGER[15:] == [
            {"name": "Round-share series model", "holdout": "2025+26", "score": "t=-1.80/-1.04",
             "verdict": "rejected"},
            {"name": "Lineup player-skill model (ADF)", "holdout": "2025+26", "score": "t=-1.19/-2.68",
             "verdict": "rejected"},
            {"name": "Stacked ensemble (Elo + round-share + lineup)", "holdout": "2025+26", "score": "t=+1.66/+1.29",
             "verdict": "not proven"},
            {"name": "Batch Bradley-Terry refit", "holdout": "2025+26", "score": "t=-2.09/-1.28",
             "verdict": "rejected"},
            {"name": "Gradient-boosted Elo residual", "holdout": "2025+26", "score": "t=+0.00/+0.00",
             "verdict": "rejected"},
            {"name": "State-space map-level Bradley-Terry", "holdout": "2025+26", "score": "t=-2.39/-1.96",
             "verdict": "rejected"},
            {"name": "Stack plus batch BT input", "holdout": "2025+26", "score": "t=+1.63/+1.22",
             "verdict": "not proven"},
            {"name": "Stack with fitted temperature", "holdout": "2025+26", "score": "t=+0.22/+0.85",
             "verdict": "not proven"},
            {"name": "Stack plus fast/slow input", "holdout": "2025+26", "score": "t=+1.42/+0.94",
             "verdict": "not proven"},
            {"name": "Experience-gated stack", "holdout": "2025+26", "score": "t=+1.55/+0.58",
             "verdict": "not proven"},
            {"name": "Stack plus as-of lineup form", "holdout": "2025+26", "score": "t=+2.31/-0.64",
             "verdict": "rejected"},
            {"name": "Elo plus economy profile", "holdout": "2025+26", "score": "t=+1.22/+0.50",
             "verdict": "not proven"},
            {"name": "Elo plus map veto edge", "holdout": "2025+26", "score": "t=+1.18/+0.34",
             "verdict": "not proven"},
        ]
E       AssertionError: assert [{'name': 'Ro...jected'}, ...] == [{'name': 'Ro...jected'}, ...]
E         
E         Right contains 2 more items, first extra item: {'name': 'Elo plus economy profile', 'holdout': '2025+26', 'score': 't=+1.22/+0.50', 'verdict': 'not proven'}
E         Use -v to get more diff

tests/test_dashboard_ledger.py:19: AssertionError
=========================== short test summary info ============================
FAILED tests/test_dashboard_ledger.py::test_experiment_ledger_rows - Assertio...
1 failed in 0.47s
Exit status: 1
```

## After production edit

```text
$ PYTHONPATH=src /opt/proj/venv/bin/python -m pytest -q -p no:cacheprovider tests/test_dashboard_ledger.py::test_experiment_ledger_rows
.                                                                        [100%]
1 passed in 0.44s
Exit status: 0
```
