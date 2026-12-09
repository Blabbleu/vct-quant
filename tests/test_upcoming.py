import duckdb
import numpy as np
import pandas as pd
import pytest
import copy
import json

from vct_quant.etl import events
from vct_quant.etl.normalize import official_match_details, official_upcoming
from vct_quant.features.build import (
    add_map_predictions,
    add_score_predictions,
    current_rankings,
    predict_upcoming,
)
from vct_quant.features.ratings import expected_score
from vct_quant.models import shadow
from vct_quant.ingest import vlrgg


@pytest.mark.parametrize("year", [None, 2026, 2027])
def test_latam_final_feeder_tier(year):
    assert events.competition_tier("  VCT 2027: America Kickoff - LATAM Final  ", year) == 2


def test_latam_final_scope():
    assert events.OPEN_ERA_TITLE_SEASON is False
    for title in ("VCT 2026: America Kickoff - LATAM Final",
                  "VCT 2028: America Kickoff - LATAM Final",
                  "VCT 2027: America Kickoff - Brazil Final",
                  "VCT 2027: America Kickoff"):
        assert events.competition_tier(title, 2026) == 1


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
    assert out.match_id.tolist() == [999002, 999003]
    assert out.tier.tolist() == [1, 3]
    details = {"data": {"segments": [{"match_id": "798650",
        "event": {"name": title + " Final", "series": "Final"},
        "date": "2026-12-20", "teams": [
            {"name": "9z Globant", "score": ""}, {"name": "LEONES", "score": ""}],
        "maps": []}]}}
    assert official_match_details(details).empty


@pytest.mark.parametrize("title", ["VCT 2027: Pacific Kickoff - SEA Qualifier Playoffs", "VCT 2027: Pacific Kickoff - Japan Qualifier"])
@pytest.mark.parametrize("year", [None, 2026, 2027])
def test_regional_qualifiers_use_explicit_title_season(title, year):
    assert events.competition_tier(title, year) == 2


def test_regional_qualifier_scope():
    assert events.OPEN_ERA_TITLE_SEASON is False
    assert events.competition_tier("VCT 2026: Pacific Kickoff - Japan Qualifier", 2026) == 1
    assert events.competition_tier("VCT 2028: Pacific Kickoff - Japan Qualifier", 2026) == 2
    assert events.competition_tier("VCT 2027: Pacific Kickoff", 2026) == 1
    assert events.competition_tier("VCT 2027: Pacific Qualifier", 2026) == 1
    assert events.competition_tier("VCT 2027: Pacific LCQ", 2026) == 1
    assert events.competition_tier("Game Changers 2027: Pacific Kickoff - Japan Qualifier", 2026) == 3


def test_fetch_normalizes_both_page_forms_without_mutation(monkeypatch, tmp_path):
    con = duckdb.connect()
    con.execute("CREATE TABLE team (team_id BIGINT, name TEXT)")
    con.execute("CREATE TABLE match_team (team_id BIGINT, team_name TEXT)")
    con.execute("CREATE TABLE event (event_id BIGINT, name TEXT, tier SMALLINT)")
    titles = ["VCT 2027: Pacific Kickoff - SEA Qualifier Playoffs",
              "VCT 2027: Pacific Kickoff - Japan Qualifier", "VCT 2027: Pacific Kickoff",
              "Game Changers 2027: Pacific"]
    rows = [{"match_event": title, "unix_timestamp": "2026-12-20 09:00:00",
             "match_page": f"{100 + index}/fixture", "match_series": "Group Stage",
             "team1": "A", "team2": "B", "time_until_match": "1h"}
            for index, title in enumerate(titles)]
    frames = []
    monkeypatch.setattr(vlrgg, "RAW_VLRGG_DIR", tmp_path)
    for absolute in (False, True):
        payload = {"status": "success", "data": {"status": 200, "segments": copy.deepcopy(rows)}}
        if absolute:
            for row in payload["data"]["segments"]:
                row["match_page"] = "https://vlr.gg/" + row["match_page"]
        original = copy.deepcopy(payload)
        monkeypatch.setattr(vlrgg, "_get", lambda *args, **kwargs: payload)
        fetched = vlrgg.fetch_upcoming_matches()
        frames.append(official_upcoming(fetched, con))
        assert payload == fetched == original
        assert json.loads(sorted(tmp_path.glob("*.json"))[-1].read_text()) == original
    pd.testing.assert_frame_equal(*frames)
    assert frames[0].match_id.tolist() == [102, 103]
    assert frames[0].tier.tolist() == [1, 3]
    assert frames[0].vlr_url.tolist() == ["https://www.vlr.gg/102/fixture", "https://www.vlr.gg/103/fixture"]


def test_normalizer_rejects_invalid_row_before_tier_filter():
    payload = {"data": {"segments": [{"match_event": "Unrelated tournament",
        "unix_timestamp": "2026-12-20", "match_page": "https://evil.com/44",
        "match_series": "Final", "team1": "A", "team2": "B", "time_until_match": "1h"}]}}
    with pytest.raises(ValueError, match="invalid match_upcoming feed"):
        official_upcoming(payload)


def test_official_upcoming_filters_and_resolves_ids():
    con = duckdb.connect()
    con.execute("CREATE TABLE team (team_id BIGINT, name TEXT)")
    con.execute("CREATE TABLE match_team (team_id BIGINT, team_name TEXT)")
    con.execute("CREATE TABLE event (event_id BIGINT, name TEXT, tier SMALLINT)")
    con.execute("INSERT INTO team VALUES (1, 'GIANTX'), (2, 'Team Liquid')")
    con.execute("INSERT INTO event VALUES (10, 'VCT 2026: EMEA Stage 2', 1)")
    payload = {"data": {"segments": [
        {
            "team1": "GIANTX", "team2": "Team Liquid",
            "match_event": "VCT 2026: EMEA Stage 2",
            "match_series": "Group Stage: Week 3",
            "unix_timestamp": "2026-07-29 15:00:00",
            "match_page": "712824/giantx-vs-team-liquid",
            "time_until_match": "20h",
        },
        {
            "team1": "SK Nebula", "team2": "G2 Gozen",
            "match_event": "Game Changers 2026: EMEA Stage 3",
            "match_series": "Group Stage",
            "unix_timestamp": "2026-07-29 15:00:00",
            "match_page": "716585/sk-nebula-vs-g2-gozen",
            "time_until_match": "20h",
        },
    ]}}

    out = official_upcoming(payload, con)

    assert out[[
        "match_id", "event_id", "best_of", "team_a_id", "team_a_key",
        "team_b_id", "team_b_key",
    ]].iloc[0].tolist() == [712824, 10, 3, 1, "1", 2, "2"]
    assert out.tier.tolist() == [1, 3]  # Game Changers kept, as its own pool


def test_november_2026_2027_lcq_is_excluded_only_when_opted_in(monkeypatch):
    con = duckdb.connect()
    con.execute("CREATE TABLE team (team_id BIGINT, name TEXT)")
    con.execute("CREATE TABLE match_team (team_id BIGINT, team_name TEXT)")
    con.execute("CREATE TABLE event (event_id BIGINT, name TEXT, tier SMALLINT)")
    payload = {"data": {"segments": [{
        "team1": "A", "team2": "B", "match_event": "VCT 2027: Pacific LCQ",
        "match_series": "Group Stage", "unix_timestamp": "2026-11-15 09:00:00",
        "match_page": "999001/a-vs-b", "time_until_match": "30d",
    }]}}
    assert official_upcoming(payload, con).match_id.tolist() == [999001]
    monkeypatch.setattr(events, "OPEN_ERA_TITLE_SEASON", True)
    assert official_upcoming(payload, con).empty


def test_official_match_details_normalizes_later_fixture():
    payload = {"data": {"segments": [{
        "match_id": "706376",
        "event": {
            "name": "VCT 2026: Americas Stage 2 Group Stage: Week 4",
            "series": "Group Stage: Week 4",
        },
        "date": "Saturday, August 8 5:00 PM EDT",
        "status": "10d 4h",
        "teams": [
            {"id": "2355", "name": "KRÜ Esports", "score": ""},
            {"id": "2", "name": "Sentinels", "score": ""},
        ],
        "maps": [{"map_name": "TBD"}] * 3,
    }]}}

    out = official_match_details(payload).iloc[0]

    assert out[["match_id", "event_name", "best_of"]].tolist() == [
        706376, "VCT 2026: Americas Stage 2", 3,
    ]
    assert out[["team_a_key", "team_b_key"]].tolist() == ["2355", "2"]
    assert out.map_picks == []


def test_official_match_details_extracts_announced_map_picks():
    payload = {"data": {"segments": [{
        "match_id": "1",
        "event": {
            "name": "VCT 2026: Americas Stage 2 Group Stage",
            "series": "Group Stage",
        },
        "teams": [
            {"id": "1", "name": "Alpha", "score": ""},
            {"id": "2", "name": "Bravo", "score": ""},
        ],
        "maps": [
            {"map_name": "Lotus PICK"},
            {"map_name": "Haven"},
            {"map_name": "Ascent"},
        ],
    }]}}

    assert official_match_details(payload).map_picks.iloc[0] == [
        "Lotus", "Haven", "Ascent",
    ]


def test_predict_upcoming_replays_existing_elo():
    history = pd.DataFrame({
        "match_id": [1],
        "tier": [1],
        "team_a": ["1"],
        "team_b": ["2"],
        "maps_a": [2],
        "maps_b": [0],
        "score_a": [1.0],
    })
    fixtures = pd.DataFrame({
        "team_a_key": ["1", "2"],
        "team_b_key": ["2", "new"],
    })

    out = predict_upcoming(fixtures, history)

    assert out.loc[0, "p_team_a_win"] > 0.5
    assert out.loc[1, "p_team_a_win"] < 0.5
    assert (out.p_team_a_win + out.p_team_b_win).eq(1).all()
    assert out.ratings_through_match_id.tolist() == [1, 1]
    assert out.score_probabilities.map(lambda scores: abs(sum(scores.values()) - 1)).lt(1e-12).all()


def test_official_ensemble_is_promoted_by_default(monkeypatch):
    history = pd.DataFrame({
        "match_id": [1, 2], "tier": [1, 1], "team_a": ["a", "b"],
        "team_b": ["b", "a"], "maps_a": [2, 0], "maps_b": [0, 2],
        "score_a": [1.0, 0.0],
    })
    fixtures = pd.DataFrame({"team_a_key": ["a"], "team_b_key": ["b"]})
    assert shadow.PROMOTE_ENSEMBLE is True

    monkeypatch.setattr(
        shadow, "ensemble_probability",
        lambda frame, hist: pd.Series([0.73], index=frame.index),
    )
    promoted = predict_upcoming(fixtures, history)

    assert promoted.loc[0, "p_team_a_win"] == pytest.approx(0.73)
    assert promoted.loc[0, "p_team_a_win_elo"] == pytest.approx(
        expected_score(promoted.loc[0, "elo_a"], promoted.loc[0, "elo_b"])
    )


def test_official_ensemble_promotion_switch_keeps_elo_and_recomputes_scores(monkeypatch):
    history = pd.DataFrame({
        "match_id": [1, 2], "tier": [1, 1], "team_a": ["a", "b"],
        "team_b": ["b", "a"], "maps_a": [2, 0], "maps_b": [0, 2],
        "score_a": [1.0, 0.0],
    })
    fixtures = pd.DataFrame({
        "team_a_key": ["a", "a"], "team_b_key": ["b", "new"],
        "best_of": [3, 3],
    })
    monkeypatch.setattr(shadow, "PROMOTE_ENSEMBLE", False)
    baseline = predict_upcoming(fixtures, history)
    assert "p_team_a_win_elo" not in baseline
    pd.testing.assert_frame_equal(baseline, predict_upcoming(fixtures, history))

    monkeypatch.setattr(shadow, "ensemble_probability", lambda frame, hist: pd.Series([0.8, np.nan], index=frame.index))
    monkeypatch.setattr(shadow, "PROMOTE_ENSEMBLE", True)
    promoted = predict_upcoming(fixtures, history)
    assert promoted.loc[0, "p_team_a_win"] == pytest.approx(0.8)
    assert promoted.loc[0, "p_team_a_win_elo"] == pytest.approx(baseline.loc[0, "p_team_a_win"])
    assert promoted.loc[0, "p_team_b_win"] == pytest.approx(0.2)
    direct_fixture = fixtures.iloc[[0]].copy()
    direct_fixture["p_team_a_win"] = 0.8
    direct_fixture["p_team_b_win"] = 0.2
    direct = add_score_predictions(direct_fixture)
    assert promoted.loc[0, "p_sweep"] == pytest.approx(direct.loc[0, "p_sweep"])
    assert promoted.loc[0, "score_probabilities"] == direct.loc[0, "score_probabilities"]
    assert promoted.loc[1, "p_team_a_win"] == pytest.approx(baseline.loc[1, "p_team_a_win"])
    assert promoted.loc[1, "p_team_a_win_elo"] == pytest.approx(baseline.loc[1, "p_team_a_win"])

    gc_history = history.assign(tier=3)
    gc_fixture = fixtures.iloc[[0]].assign(tier=3)
    assert "p_team_a_win_elo" not in predict_upcoming(gc_fixture, gc_history)


def test_current_rankings_only_includes_latest_tier_one_season():
    history = pd.DataFrame({
        "match_id": [1, 2],
        "tier": [1, 1],
        "year": [2025, 2026],
        "team_a": ["old", "1"],
        "team_b": ["1", "2"],
        "team_a_name": ["Retired Team", "Alpha"],
        "team_b_name": ["Alpha", "Bravo"],
        "maps_a": [2, 2],
        "maps_b": [0, 0],
        "score_a": [1.0, 1.0],
    })

    out = current_rankings(history)

    assert out.team_name.tolist() == ["Alpha", "Bravo"]
    assert out["rank"].tolist() == [1, 2]
    assert out.season.tolist() == [2026, 2026]


def test_known_map_picks_condition_the_score_distribution():
    history = pd.DataFrame([
        {"map_name": name, "team_a": "1", "team_b": "2", "score_a": score}
        for name, score in [
            ("ascent", 1.0), ("ascent", 1.0), ("bind", 0.0),
            ("bind", 0.0), ("haven", 1.0),
        ]
    ])
    fixture = pd.DataFrame([{
        "team_a_key": "1",
        "team_b_key": "2",
        "event_series": "Group Stage",
        "best_of": 3,
        "p_team_a_win": 0.5,
        "p_team_b_win": 0.5,
    }])

    out = add_map_predictions(fixture, ["ascent", "bind", "haven"], history)
    maps = out.map_predictions.iloc[0]

    assert maps[0]["p_team_a_win"] > 0.5
    assert maps[1]["p_team_a_win"] < 0.5
    assert abs(sum(out.score_probabilities.iloc[0].values()) - 1.0) < 1e-12
