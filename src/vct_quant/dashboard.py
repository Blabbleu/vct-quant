"""The dashboard payload: every number the desk page shows.

One module so every front door agrees. `python -m vct_quant.dashboard` prints it
as JSON -- that is what server.js shells out to, since the Elo replay and the
DuckDB reads live here in Python -- and `scripts/report.py` bakes the same
payload into a standalone file for publishing.
Results are cached against the database's mtime, so a page refresh is free until
the next `vct update` rewrites the file.
"""
from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache

import numpy as np
import pandas as pd

from . import db, live_calibration, live_checkpoint
from .config import DB_PATH, PROCESSED_DIR
from .eval import metrics
from .eval.backtest import walk_forward_splits
from .features.build import (
    GC_K,
    current_rankings,
    elo_k,
    margin_signal,
    match_sequence,
)
from .features.ratings import compute_elo
from .logos import load_logos, load_tags
from .live_grading import graded_forecasts

MAX_SPREAD = 0.10

# Experiments settled in CLAUDE.md and docs/research.
LEDGER = [
    {"name": "Margin-aware Elo (map share, K=48)", "holdout": "walk-forward Tier 1",
     "score": "0.6567", "verdict": "shipped"},
    {"name": "Binary win/loss signal", "holdout": "2023-24 Kaggle", "score": "0.6475",
     "verdict": "rejected"},
    {"name": "Round-share signal", "holdout": "2023-24 Kaggle", "score": "0.6441",
     "verdict": "rejected"},
    {"name": "Logistic calibration on Elo diff", "holdout": "2024", "score": "0.6790",
     "verdict": "rejected"},
    {"name": "Tier-2 results in the same pool", "holdout": "2025", "score": "0.6523",
     "verdict": "rejected"},
    {"name": "Gradient boosting (Elo + form + churn)", "holdout": "2025", "score": "0.6957",
     "verdict": "rejected"},
    {"name": "Glicko, season RD widening", "holdout": "2025", "score": "0.6462",
     "verdict": "rejected"},
    {"name": "Glicko, roster-churn RD widening", "holdout": "2026 (locked)", "score": "0.6670",
     "verdict": "rejected"},
    {"name": "Per-region offsets at internationals", "holdout": "2023-24 internationals",
     "score": "no gain at any k", "verdict": "rejected"},
    {"name": "One-parameter shrink, fit on prior year", "holdout": "2026", "score": "0.6634",
     "verdict": "not proven"},
    {"name": "Fast/slow Elo ensemble (0.7 K16 + 0.3 K256)", "holdout": "2025+26 (t=+1.70)",
     "score": "0.6488 wf", "verdict": "shadow"},
    {"name": "Online shrink, trailing 500", "holdout": "2025+26 (t=+1.21)",
     "score": "0.6642 '26", "verdict": "shadow"},
    {"name": "Player-level Elo blend", "holdout": "2025+26", "score": "t=+0.31",
     "verdict": "rejected"},
    {"name": "Inactivity decay (calendar days)", "holdout": "2025+26", "score": "t=+0.00",
     "verdict": "rejected"},
    {"name": "Best-of-aware map Elo", "holdout": "2025+26", "score": "t=-4.24",
     "verdict": "rejected"},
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


def _pool(tiers: tuple[int, ...], k) -> tuple[pd.DataFrame, np.ndarray]:
    df = match_sequence(tiers=tiers)
    rows = compute_elo(
        zip(df.match_id, df.team_a, df.team_b, margin_signal(df).to_numpy()),
        k=k(df) if callable(k) else k,
    )[0]
    return df, np.array([row["p_a_win"] for row in rows])


def official_backtest() -> dict:
    """Walk-forward Tier-1 Elo: the number every experiment is measured against."""
    df, p = _pool((1, 2), lambda d: elo_k(d.tier))
    y = df.score_a.to_numpy()
    scored = (y != 0.5) & df.tier.eq(1).to_numpy()
    folds, ys, ps = [], [], []
    for i, (_, test) in enumerate(walk_forward_splits(pd.Series(df.match_id), n_splits=5)):
        m = test & scored
        folds.append({"fold": i, "n": int(m.sum()),
                      "log_loss": float(metrics.log_loss(y[m], p[m]))})
        ys.append(y[m])
        ps.append(p[m])
    y, p = np.concatenate(ys), np.concatenate(ps)
    table = metrics.calibration_table(y, p, bins=10)
    return {
        "n": int(len(y)),
        "log_loss": float(metrics.log_loss(y, p)),
        "brier": float(metrics.brier_score(y, p)),
        "accuracy": float(((p > 0.5) == (y > 0.5)).mean()),
        "folds": folds,
        "calibration": [
            {"predicted": float(r.predicted), "actual": float(r.actual), "n": int(r.n)}
            for r in table.itertuples()
        ],
    }


def gc_pool() -> dict:
    """Game Changers is a separate pool; K is still the untuned placeholder."""
    df, p = _pool((3,), GC_K)
    y = df.score_a.to_numpy()
    m = (y != 0.5) & df.year.gt(2024).to_numpy()
    return {"n": int(m.sum()), "log_loss": float(metrics.log_loss(y[m], p[m])),
            "k": float(GC_K), "matches": int(len(df))}


def graded_log() -> dict:
    """Live forecasts scored against results: the only holdout never tuned on."""
    path = PROCESSED_DIR / "prediction_log.parquet"
    out = {"logged": 0, "graded": 0, "rows": []}
    if not path.exists():
        return out
    log = pd.read_parquet(path)
    scored = graded_forecasts(log)
    out["logged"] = scored.attrs["logged"]
    out["graded"] = int(len(scored))
    if scored.empty:
        return out
    y = scored.y.to_numpy()
    p = scored.p_team_a_win.to_numpy()
    out["log_loss"] = float(metrics.log_loss(y, p))
    out["brier"] = float(metrics.brier_score(y, p))
    liquid = scored.p_market_a.notna() & (scored.market_spread.fillna(1) <= MAX_SPREAD)
    if liquid.sum() >= 2:
        ym, pm = y[liquid.to_numpy()], scored.p_market_a[liquid].to_numpy()
        out["market"] = {
            "n": int(liquid.sum()),
            "elo": float(metrics.log_loss(ym, p[liquid.to_numpy()])),
            "market": float(metrics.log_loss(ym, pm)),
        }
    shadows = {}
    for column, name in (("p_team_a_win_ensemble", "ensemble"),
                         ("p_team_a_win_calibrated", "shrink"),
                         ("p_team_a_win_carryover", "carry-over"),
                         ("p_team_a_win_gc_side", "GC side advantage")):
        if column not in scored:
            continue
        has = scored[column].notna().to_numpy()
        if has.sum():
            baseline = live_checkpoint.elo_baseline(scored).to_numpy()
            base = live_checkpoint.per_match_loss(y[has], baseline[has])
            shadow = live_checkpoint.per_match_loss(y[has], scored[column].to_numpy()[has])
            shadows[name] = {
                "n": int(has.sum()),
                "elo": float(metrics.log_loss(y[has], baseline[has])),
                "shadow": float(metrics.log_loss(y[has], scored[column].to_numpy()[has])),
                "t": live_checkpoint.paired_t(base - shadow),  # positive = shadow better
            }
    out["shadows"] = shadows
    out["by_tier"] = live_calibration.live_breakdown(pd.DataFrame({
        "y": y, "p": p, "tier": scored.tier.to_numpy() if "tier" in scored else None,
        "p_market_a": scored.p_market_a.to_numpy(), "market_spread": scored.market_spread.to_numpy(),
    }))
    try:
        out["checkpoint"] = live_checkpoint.checkpoint_status(
            scored.assign(y=y), live_checkpoint.grand_final_id())
    except (OSError, ValueError, KeyError):
        out["checkpoint"] = None
    logos, tags = load_logos(), load_tags()
    out["rows"] = [
        {"match_id": int(r.match_id), "team_a": r.team_a_name, "team_b": r.team_b_name,
         "logo_a": _logo(logos, r.team_a_key), "logo_b": _logo(logos, r.team_b_key),
            "tag_a": _logo(tags, r.team_a_key), "tag_b": _logo(tags, r.team_b_key),
         "p": float(r.p_team_a_win), "won": bool(r.y),
         "market": None if pd.isna(r.p_market_a) else float(r.p_market_a)}
        for r in scored.itertuples()
    ]
    return out


def _logo(logos: dict[str, str], key) -> str | None:
    """Lookup by team key in a logo or tag map; None for unknown/missing keys."""
    return None if key is None or pd.isna(key) else logos.get(str(key))


def score_distribution(scores, best_of) -> list[dict] | None:
    """Exact-score forecast as ordered rows, or None if it is not a clean one.

    Parquet stores the dict column as a struct, so a Bo3 row read back beside
    a Bo5 row carries the other format's keys as None: those are dropped.
    Anything incomplete, non-finite or not summing to one is withheld rather
    than shown as a misleading partial distribution.
    """
    try:
        best_of = int(best_of)
        items = dict(scores).items()
    except (TypeError, ValueError):
        return None
    if best_of not in (3, 5):
        return None
    wins = best_of // 2 + 1
    order = [f"{wins}-{lost}" for lost in range(wins)] + [
        f"{lost}-{wins}" for lost in reversed(range(wins))
    ]
    kept = {k: v for k, v in items if v is not None}
    if set(kept) != set(order):
        return None
    try:
        values = [float(kept[k]) for k in order]
    except (TypeError, ValueError):
        return None
    if not all(np.isfinite(values)) or min(values) < 0 or abs(sum(values) - 1) > 1e-6:
        return None
    return [{"score": k, "p": v} for k, v in zip(order, values)]


def playoff_schedule(match_ids: list[int]) -> list[dict]:
    """Kick-off, format, and known teams for requested playoff match IDs.

    The upcoming feed is authoritative while it has named teams. Once a match
    leaves that feed, use its last pre-match prediction-log row as a fixture.
    """
    requested = set(match_ids)
    if not requested:
        return []

    def named(r) -> bool:
        return (r.team_a_name != "TBD" and r.team_b_name != "TBD"
                and isinstance(r.team_a_key, str) and r.team_a_key.isdigit()
                and isinstance(r.team_b_key, str) and r.team_b_key.isdigit())

    selected = {}
    upcoming = PROCESSED_DIR / "upcoming_tier1.parquet"
    if upcoming.exists():
        up = pd.read_parquet(upcoming, columns=["match_id", "scheduled_at", "best_of",
                                               "team_a_name", "team_b_name", "team_a_key", "team_b_key"])
        up = up[up.match_id.isin(requested)].sort_values("scheduled_at")
        for r in up.itertuples():
            if pd.isna(r.scheduled_at):
                continue
            # A named upcoming row wins. A TBD row is retained only if no log
            # fixture can replace it.
            if r.match_id not in selected or named(r):
                selected[r.match_id] = r

    missing = requested - {mid for mid, r in selected.items() if named(r)}
    log_path = PROCESSED_DIR / "prediction_log.parquet"
    if missing and log_path.exists():
        log = pd.read_parquet(log_path)
        forecast_columns = {"p_team_a_win", "rating_matches_a", "rating_matches_b"}.issubset(log.columns)
        log = log[log.match_id.isin(missing)].sort_values("predicted_at")
        for r in log.itertuples():
            if pd.isna(r.scheduled_at):
                continue
            selected[r.match_id] = r

    rows = []
    for mid, r in selected.items():
        row = {"match_id": int(mid), "start": r.scheduled_at.isoformat(),
               "best_of": int(r.best_of) if pd.notna(r.best_of) else None}
        if named(r):
            row["teams"] = [r.team_a_name, r.team_b_name]
            row["team_ids"] = [int(r.team_a_key), int(r.team_b_key)]
            # Only echo a forecast made before the reported kickoff, with the
            # same pair of teams as the schedule row.
            if mid in missing and forecast_columns:
                candidates = log[(log.match_id == mid) & (log.predicted_at < r.scheduled_at)].sort_values("predicted_at", ascending=False)
                for forecast in candidates.itertuples():
                    keys = (str(forecast.team_a_key), str(forecast.team_b_key))
                    wanted = (str(r.team_a_key), str(r.team_b_key))
                    try:
                        p = float(forecast.p_team_a_win)
                        counts = [int(forecast.rating_matches_a), int(forecast.rating_matches_b)]
                    except (TypeError, ValueError, OverflowError):
                        continue
                    if keys == wanted:
                        pass
                    elif keys == wanted[::-1]:
                        p, counts = 1 - p, counts[::-1]
                    else:
                        continue
                    if pd.notna(p) and 0 <= p <= 1:
                        row["p_a"], row["matches"] = p, counts
                        break
        rows.append(row)
    return sorted(rows, key=lambda row: row["start"])


def fixtures() -> list[dict]:
    path = PROCESSED_DIR / "upcoming_tier1.parquet"
    if not path.exists():
        return []
    logos, tags = load_logos(), load_tags()
    up = pd.read_parquet(path).sort_values("scheduled_at")
    up = up[up.team_a_name.ne("TBD") & up.team_b_name.ne("TBD")]
    return [
        {
            "match_id": int(r.match_id),
            "start": r.scheduled_at.isoformat(),
            "event": r.event_name,
            "series": r.event_series,
            "tier": int(r.tier) if pd.notna(r.tier) else 1,
            "best_of": int(r.best_of),
            "team_a": r.team_a_name, "team_b": r.team_b_name,
            "logo_a": _logo(logos, r.team_a_key), "logo_b": _logo(logos, r.team_b_key),
            "tag_a": _logo(tags, r.team_a_key), "tag_b": _logo(tags, r.team_b_key),
            "elo_a": float(r.elo_a), "elo_b": float(r.elo_b),
            "p_a": float(r.p_team_a_win),
            "p_sweep": float(r.p_sweep),
            "scores": score_distribution(getattr(r, "score_probabilities", None), r.best_of),
            "matches_a": int(r.rating_matches_a), "matches_b": int(r.rating_matches_b),
            "market": None if pd.isna(r.p_market_a) else float(r.p_market_a),
            "spread": None if pd.isna(r.market_spread) else float(r.market_spread),
            "volume": None if pd.isna(r.market_volume) else float(r.market_volume),
            "url": r.vlr_url,
        }
        for r in up.itertuples()
    ]


def coverage() -> dict:
    con = db.connect(read_only=True)
    try:
        matches, dated, latest = con.execute(
            "SELECT count(*), count(completed_at), cast(max(completed_at) AS VARCHAR) FROM match"
        ).fetchone()
        tiers = dict(con.execute("""
            SELECT e.tier, count(*) FROM match m JOIN event e USING (event_id)
            WHERE e.tier IS NOT NULL GROUP BY 1
        """).fetchall())
    finally:
        con.close()
    return {"matches": int(matches), "dated": int(dated), "latest_result": latest,
            "tier_1": int(tiers.get(1, 0)), "tier_2": int(tiers.get(2, 0)),
            "tier_3": int(tiers.get(3, 0))}

def _db_stamp() -> float:
    """Cache key: the database's mtime, so `vct update` invalidates everything."""
    try:
        return DB_PATH.stat().st_mtime
    except OSError:
        return 0.0


@lru_cache(maxsize=4)
def _cached(stamp: float) -> dict:
    rankings = current_rankings().head(24)  # the leaderboard and the matchup picker
    logos, tags = load_logos(), load_tags()
    return {
        "coverage": coverage(),
        "backtest": official_backtest(),
        "gc": gc_pool(),
        "rankings": [
            {"rank": int(r.rank), "team": r.team_name, "elo": float(r.elo),
             "matches": int(r.season_matches), "logo": logos.get(str(r.team_key)),
             "tag": tags.get(str(r.team_key))}
            for r in rankings.itertuples()
        ],
        "season": int(rankings.season.iloc[0]) if not rankings.empty else None,
        "ledger": LEDGER,
    }


def snapshot() -> dict:
    """Everything the page renders. Elo replays are cached; fixtures never are."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **_cached(_db_stamp()),
        # Both read parquet written by `vct update`, so they are cheap and always fresh.
        "live": graded_log(),
        "fixtures": fixtures(),
    }


def main() -> None:
    """Print the payload as JSON on stdout: the backend's data source."""
    import json
    import sys

    json.dump(snapshot(), sys.stdout, separators=(",", ":"))


if __name__ == "__main__":
    main()
