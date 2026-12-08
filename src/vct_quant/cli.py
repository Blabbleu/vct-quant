"""Command-line entrypoints. Installed as `vct` (see pyproject.toml)."""
from __future__ import annotations

import argparse


def _materialize_upcoming(data):
    from .config import PROCESSED_DIR
    from .etl.normalize import official_upcoming
    from .features.build import predict_upcoming

    fixtures = _attach_market(predict_upcoming(official_upcoming(data)))
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    path = PROCESSED_DIR / "upcoming_tier1.parquet"
    fixtures.to_parquet(path, index=False)
    _log_predictions(fixtures, PROCESSED_DIR / "prediction_log.parquet")
    return fixtures, path


def _attach_market(fixtures):
    """Add Polymarket prices; a market outage must not block the Elo forecast."""
    import requests

    from .etl.markets import attach_market_prices, moneylines
    from .ingest import polymarket

    try:
        events = polymarket.fetch_valorant_events()
    except requests.RequestException as exc:
        print(f"Polymarket unavailable ({type(exc).__name__}); logging Elo only")
        events = []
    return attach_market_prices(fixtures, moneylines(events))


def _log_predictions(fixtures, path) -> None:
    """Append forecasts so they can be scored after the matches are played.

    The upcoming cache is overwritten on every refresh; this log is not. TBD
    pairings carry a placeholder 50/50 and are skipped. Grading must use the
    last row per match with predicted_at before scheduled_at.
    """
    import pandas as pd

    known = fixtures[fixtures.team_a_name.ne("TBD") & fixtures.team_b_name.ne("TBD")]
    if known.empty:
        return
    from .gc_exact_score_shadow import add_shadow

    previous = pd.read_parquet(path) if path.exists() else None
    predicted_at = pd.Timestamp.now(tz="UTC")
    rows = known.drop(columns=["score_probabilities", "time_until_match"], errors="ignore")
    rows = add_shadow(rows, fixtures, previous, predicted_at)
    rows.insert(0, "predicted_at", predicted_at)
    if previous is not None:
        rows = pd.concat([previous, rows], ignore_index=True)
    rows.to_parquet(path, index=False)


def _predict_match_details(data):
    from .etl.normalize import official_match_details
    from .features.build import predict_upcoming

    fixture = official_match_details(data)
    return predict_upcoming(fixture) if not fixture.empty else fixture


def _refresh_prediction(match_id):
    from .ingest import vlrgg

    return _predict_match_details(vlrgg.fetch_match_details(match_id))


def _print_predictions(fixtures) -> None:
    import pandas as pd

    display = fixtures[[
        "match_id", "scheduled_at", "event_name", "team_a_name",
        "p_team_a_win", "team_b_name", "p_team_b_win",
        "most_likely_score", "p_most_likely_score",
    ]].copy()
    display["p_team_a_win"] = display.p_team_a_win.map("{:.1%}".format)
    display["p_team_b_win"] = display.p_team_b_win.map("{:.1%}".format)
    display["p_most_likely_score"] = display.p_most_likely_score.map("{:.1%}".format)
    if "p_market_a" in fixtures:
        display.insert(
            display.columns.get_loc("p_team_a_win") + 1, "market_a",
            fixtures.p_market_a.map(lambda p: "-" if pd.isna(p) else f"{p:.1%}"),
        )
    print(display.to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(prog="vct", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-db", help="Create the DuckDB database from sql/schema.sql")
    sub.add_parser("update", help="Refresh results, ratings, fixtures, and predictions")
    p = sub.add_parser("ingest-vlrgg", help="Fetch from vlrggapi into data/raw/vlrgg")
    p.add_argument(
        "--what", choices=["results", "upcoming"], default="results",
        help="Which match feed to fetch",
    )
    sub.add_parser("download-kaggle", help="Download/refresh the Kaggle VCT dataset")
    sub.add_parser("inspect-kaggle", help="List Kaggle CSVs and their columns")
    sub.add_parser("load-kaggle", help="Load Kaggle CSVs into the canonical tables")
    sub.add_parser("load-vlrgg", help="Merge the vlrggapi event harvest into match/match_team")
    p = sub.add_parser("load-vlrgg-details", help="Load harvested maps and player stats")
    p.add_argument("--match-id", type=int, help="Restrict the load to one positive match ID")
    p = sub.add_parser(
        "predict", aliases=["prediction"],
        help="Predict one upcoming official Tier-1 match",
    )
    p.add_argument("match_id", type=int, help="Numeric vlr.gg match ID")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p.add_argument(
        "--maps", nargs="+", metavar="MAP",
        help="Ordered map picks (three for Bo3, five for Bo5)",
    )
    p = sub.add_parser("predictions", help="List all upcoming official Tier-1 predictions")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p = sub.add_parser("ranking", help="Rank current VCT teams by Elo")
    p.add_argument("--top", type=int, default=25, help="Number of teams to show (default: 25)")
    p.add_argument("--json", action="store_true", help="Emit machine-readable JSON")

    args = parser.parse_args()

    if args.cmd == "init-db":
        from . import db

        db.init_db()
        print(f"Initialized {db.DB_PATH}")
    elif args.cmd == "update":
        from requests import HTTPError

        from .etl import normalize
        from .etl.events import competition_tier, untiered_vct_titles
        from .ingest import vlrgg
        from . import recent_details

        # The loader reads event match lists, not the ~50-row results feed.
        # ponytail: newest listing page only; after a long gap run
        # scripts/backfill_vlrgg.py --pages 3 --force first.
        events = vlrgg.fetch_events(1).get("data", {}).get("segments", [])
        for title in untiered_vct_titles(e["title"] for e in events):
            print(f"WARNING: VCT-branded event has no tier and is skipped: {title!r}"
                  " (extend etl/events.py)")
        official = [e for e in events if competition_tier(e["title"]) is not None]
        for event in official:
            vlrgg.fetch_event_matches(event["event_id"])
        # Fetch every required source before the first DB write. Otherwise a
        # late upstream failure can leave results loaded but forecasts stale.
        # Reuse this validated snapshot rather than requesting upcoming again.
        upcoming = vlrgg.fetch_upcoming_matches()
        print(f"Refreshed {len(official)} recent official events")
        print(normalize.load_vlrgg_match_results())

        # The event feed has team names only. A renamed or new org shows up as
        # an unresolved name and would start a fresh 1500-rated history, so
        # fetch one detail payload per such name and resolve its ID now.
        targets = normalize.unresolved_team_detail_targets()
        if targets:
            fetched = 0
            unavailable = 0
            for match_id in targets:
                try:
                    vlrgg.fetch_match_details(match_id)
                except HTTPError as exc:
                    if exc.response is None or exc.response.status_code != 404:
                        raise
                    unavailable += 1
                    print(f"WARNING: match {match_id} detail unavailable (HTTP 404)")
                else:
                    fetched += 1
            print(f"Fetched {fetched} match details for unresolved Tier-1 teams "
                  f"({unavailable} unavailable)")
            if fetched:
                print(normalize.load_vlrgg_match_details())

        recent = recent_details.refresh_recent_details()
        print(
            f"Recent Tier-1 details: {recent['fetched']} fetched, {recent['failed']} failed "
            f"(of {recent['targets']} targets)"
        )

        fixtures, path = _materialize_upcoming(upcoming)
        upcoming_count = len(upcoming.get("data", {}).get("segments", []))
        print(
            f"Fetched {upcoming_count} upcoming entries; retained "
            f"{len(fixtures)} official -> {path}"
        )
    elif args.cmd == "ingest-vlrgg":
        from .ingest import vlrgg

        if args.what == "results":
            data = vlrgg.fetch_match_results()
            segments = data.get("data", {}).get("segments", [])
            print(f"Fetched {len(segments)} results entries -> data/raw/vlrgg/")
        else:
            data = vlrgg.fetch_upcoming_matches()
            fixtures, path = _materialize_upcoming(data)
            total = len(data.get("data", {}).get("segments", []))
            print(f"Fetched {total} upcoming entries; retained {len(fixtures)} official -> {path}")
            if not fixtures.empty:
                _print_predictions(fixtures)
    elif args.cmd == "download-kaggle":
        from .ingest import kaggle

        kaggle.download()
        print(f"Downloaded {kaggle.DATASET} -> data/raw/kaggle/")
    elif args.cmd == "inspect-kaggle":
        from .etl import normalize

        normalize.inspect_kaggle()
    elif args.cmd == "load-kaggle":
        from .etl import normalize

        print(normalize.load_kaggle())

    elif args.cmd == "load-vlrgg":
        from .etl import normalize

        print(normalize.load_vlrgg_match_results())
    elif args.cmd == "load-vlrgg-details":
        from .etl import normalize

        if args.match_id is not None and args.match_id <= 0:
            parser.error("match_id must be positive")
        print(normalize.load_vlrgg_match_details(match_id=args.match_id))
    elif args.cmd in ("predict", "prediction"):
        import pandas as pd

        from .config import PROCESSED_DIR

        if args.match_id <= 0:
            parser.error("match_id must be positive")
        path = PROCESSED_DIR / "upcoming_tier1.parquet"
        fixtures = pd.read_parquet(path) if path.exists() else pd.DataFrame()
        found = fixtures[fixtures.match_id.eq(args.match_id)] if not fixtures.empty else fixtures
        if found.empty or not args.maps:
            from requests import RequestException

            try:
                refreshed = _refresh_prediction(args.match_id)
            except RequestException:
                if found.empty:
                    raise
            else:
                if not refreshed.empty:
                    found = refreshed
        if found.empty:
            parser.error(
                f"{args.match_id} is not an upcoming official Tier-1 match"
            )

        from .features.build import add_map_predictions, add_score_predictions

        found = add_score_predictions(found)
        selected_maps = args.maps
        detected_maps = False
        if not selected_maps and "map_picks" in found:
            picks = found.map_picks.iloc[0]
            if isinstance(picks, list) and len(picks) == int(found.best_of.iloc[0]):
                selected_maps = picks
                detected_maps = True
        if selected_maps:
            try:
                found = add_map_predictions(found, selected_maps)
            except ValueError as exc:
                parser.error(str(exc))
        match = found.iloc[0]
        if args.json:
            print(match.to_json(date_format="iso"))
        else:
            print(f"{match.event_name} — {match.event_series}")
            print(f"{match.team_a_name}: {match.p_team_a_win:.1%}")
            print(f"{match.team_b_name}: {match.p_team_b_win:.1%}")
            if selected_maps:
                print(f"Maps{' (detected)' if detected_maps else ''}:")
                for map_prediction in match.map_predictions:
                    print(
                        f"  {map_prediction['map'].title()}: "
                        f"{match.team_a_name} {map_prediction['p_team_a_win']:.1%} | "
                        f"{match.team_b_name} {map_prediction['p_team_b_win']:.1%} "
                        f"(history {map_prediction['team_a_map_matches']}/"
                        f"{map_prediction['team_b_map_matches']})"
                    )
            print(f"Exact score (Bo{match.best_of}):")
            for score, probability in match.score_probabilities.items():
                a_maps, b_maps = map(int, score.split("-"))
                winner = match.team_a_name if a_maps > b_maps else match.team_b_name
                print(f"  {winner} {max(a_maps, b_maps)}-{min(a_maps, b_maps)}: {probability:.1%}")
            print(
                f"Sweep: {match.p_sweep:.1%} | Full distance: "
                f"{match.p_full_distance:.1%} | Expected maps: {match.expected_maps:.2f}"
            )
            print(f"Starts: {match.scheduled_at}")
            print(f"Ratings through match {match.ratings_through_match_id}")
            print(match.vlr_url)
    elif args.cmd == "predictions":
        import pandas as pd

        from .config import PROCESSED_DIR

        path = PROCESSED_DIR / "upcoming_tier1.parquet"
        if path.exists():
            fixtures = pd.read_parquet(path)
        else:
            from .ingest import vlrgg

            fixtures, _ = _materialize_upcoming(vlrgg.fetch_upcoming_matches())
        if fixtures.empty:
            parser.error("no official Tier-1 fixtures in the current upcoming feed")
        from .features.build import add_score_predictions

        fixtures = add_score_predictions(fixtures)
        if args.json:
            print(fixtures.to_json(orient="records", date_format="iso"))
        else:
            _print_predictions(fixtures)
    elif args.cmd == "ranking":
        from .features.build import current_rankings

        if args.top <= 0:
            parser.error("--top must be positive")
        rankings = current_rankings().head(args.top)
        if rankings.empty:
            parser.error("no completed official Tier-1 matches found")
        if args.json:
            print(rankings.to_json(orient="records"))
        else:
            display = rankings[["rank", "team_name", "elo", "season_matches"]].copy()
            display["elo"] = display.elo.map("{:.1f}".format)
            print(f"VCT {rankings.season.iloc[0]} power ranking")
            print(display.to_string(index=False))


if __name__ == "__main__":
    main()
