import json
import sys

import pandas as pd
import pytest
import requests

from vct_quant import cli
from vct_quant import config
from vct_quant.etl import normalize
from vct_quant.features import build
from vct_quant import recent_details


def _detail_http_error(status):
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(response=response)


@pytest.fixture
def offline_update(monkeypatch, tmp_path):
    from vct_quant.ingest import vlrgg

    calls = []
    snapshot = {"data": {"segments": [{"match_id": 123}]}}
    monkeypatch.setattr(sys, "argv", ["vct", "update"])
    monkeypatch.setattr(vlrgg, "fetch_events", lambda page: {"data": {"segments": []}})
    monkeypatch.setattr(vlrgg, "fetch_upcoming_matches", lambda: snapshot)
    monkeypatch.setattr(normalize, "load_vlrgg_match_results", lambda: calls.append("results"))
    monkeypatch.setattr(normalize, "load_vlrgg_match_details", lambda: calls.append("load details"))
    monkeypatch.setattr(recent_details, "refresh_recent_details", lambda: calls.append("recent") or {
        "fetched": 0, "failed": 0, "targets": 0,
    })
    def materialize(data):
        assert data is snapshot
        calls.append("materialize")
        return pd.DataFrame(), tmp_path / "upcoming.parquet"
    monkeypatch.setattr(cli, "_materialize_upcoming", materialize)
    return calls


def test_update_missing_detail_continues_and_retries(monkeypatch, offline_update, capsys):
    from vct_quant.ingest import vlrgg

    calls = offline_update
    monkeypatch.setattr(normalize, "unresolved_team_detail_targets", lambda: [791717, 42])
    def fetch(match_id):
        calls.append(match_id)
        if match_id == 791717:
            raise _detail_http_error(404)
    monkeypatch.setattr(vlrgg, "fetch_match_details", fetch)
    for _ in range(2):
        cli.main()
        output = capsys.readouterr().out
        assert "WARNING" in output and "791717" in output and "unavailable" in output
        assert "Fetched 1 match details for unresolved Tier-1 teams" in output
        assert "1 unavailable" in output
    assert calls == ["results", 791717, 42, "load details", "recent", "materialize"] * 2


@pytest.mark.parametrize("targets", [[791717, 42], []])
def test_update_all_missing_or_no_targets(monkeypatch, offline_update, capsys, targets):
    from vct_quant.ingest import vlrgg

    calls = offline_update
    monkeypatch.setattr(normalize, "unresolved_team_detail_targets", lambda: targets)
    def fetch(match_id):
        calls.append(match_id)
        raise _detail_http_error(404)
    monkeypatch.setattr(vlrgg, "fetch_match_details", fetch)
    cli.main()
    assert calls == ["results", *targets, "recent", "materialize"]
    output = capsys.readouterr().out
    if targets:
        assert "Fetched 0 match details for unresolved Tier-1 teams" in output
        assert "2 unavailable" in output
    else:
        assert "match details for unresolved" not in output


@pytest.mark.parametrize("error", [
    _detail_http_error(500), requests.HTTPError("no response"),
    requests.ConnectionError("offline"), requests.Timeout("timeout"),
    ValueError("invalid payload"), RuntimeError("unexpected"),
])
def test_update_other_detail_errors_propagate(monkeypatch, offline_update, error):
    from vct_quant.ingest import vlrgg

    monkeypatch.setattr(normalize, "unresolved_team_detail_targets", lambda: [791717, 42])
    def fetch(match_id):
        offline_update.append(match_id)
        raise error
    monkeypatch.setattr(vlrgg, "fetch_match_details", fetch)
    with pytest.raises(type(error)) as caught:
        cli.main()
    assert caught.value is error
    assert offline_update == ["results", 791717]


def test_update_detail_loader_error_propagates(monkeypatch, offline_update):
    from vct_quant.ingest import vlrgg

    monkeypatch.setattr(normalize, "unresolved_team_detail_targets", lambda: [42])
    monkeypatch.setattr(vlrgg, "fetch_match_details", lambda match_id: None)
    def fail():
        raise ValueError("loader failure")
    monkeypatch.setattr(normalize, "load_vlrgg_match_details", fail)
    with pytest.raises(ValueError, match="loader failure"):
        cli.main()
    assert offline_update == ["results"]


def test_load_vlrgg_dispatches_to_loader(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["vct", "load-vlrgg"])
    monkeypatch.setattr(normalize, "load_vlrgg_match_results", lambda: "loaded")

    cli.main()

    assert capsys.readouterr().out.strip() == "loaded"


def test_load_vlrgg_details_dispatches_to_loader(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["vct", "load-vlrgg-details"])
    calls = []
    monkeypatch.setattr(
        normalize, "load_vlrgg_match_details",
        lambda **kwargs: calls.append(kwargs) or "loaded details",
    )

    cli.main()

    assert capsys.readouterr().out.strip() == "loaded details"
    assert calls == [{"match_id": None}]

    monkeypatch.setattr(sys, "argv", ["vct", "load-vlrgg-details", "--match-id", "450589"])
    cli.main()
    assert capsys.readouterr().out.strip() == "loaded details"
    assert calls[-1] == {"match_id": 450589}


def test_load_vlrgg_details_rejects_nonpositive_match_id(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["vct", "load-vlrgg-details", "--match-id", "0"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2


def test_update_refreshes_results_before_predictions(monkeypatch, tmp_path, capsys):
    from vct_quant.ingest import vlrgg

    calls = []
    monkeypatch.setattr(sys, "argv", ["vct", "update"])
    monkeypatch.setattr(
        vlrgg, "fetch_events",
        lambda page: calls.append("fetch events") or {"data": {"segments": [
            {"event_id": 1, "title": "Valorant Champions 2026"},
            {"event_id": 2, "title": "Red Bull Home Ground"},
        ]}},
    )
    monkeypatch.setattr(
        vlrgg, "fetch_event_matches",
        lambda event_id: calls.append(f"fetch event {event_id}") or {},
    )
    monkeypatch.setattr(
        normalize, "load_vlrgg_match_results",
        lambda: calls.append("load results") or "loaded",
    )
    monkeypatch.setattr(
        normalize, "unresolved_team_detail_targets",
        lambda: calls.append("find unresolved") or [42],
    )
    monkeypatch.setattr(
        vlrgg, "fetch_match_details",
        lambda match_id: calls.append(f"fetch details {match_id}") or {},
    )
    monkeypatch.setattr(
        normalize, "load_vlrgg_match_details",
        lambda **kwargs: calls.append(f"load details {kwargs.get('match_id')}") or "details",
    )
    monkeypatch.setattr(
        cli, "_materialize_upcoming",
        lambda data: (
            calls.append("predict upcoming") or pd.DataFrame([{"match_id": 1}]),
            tmp_path / "upcoming_tier1.parquet",
        ),
    )
    monkeypatch.setattr(recent_details, "refresh_recent_details",
                        lambda: calls.append("refresh recent details") or {
                            "targets": 1, "fetched": 0, "failed": 1, "loaded": 0,
                        })
    monkeypatch.setattr(
        vlrgg, "fetch_upcoming_matches",
        lambda: calls.append("fetch upcoming") or {"data": {"segments": [1]}},
    )
    monkeypatch.setattr(
        cli, "_materialize_upcoming",
        lambda data: (
            calls.append("predict upcoming") or pd.DataFrame([{"match_id": 1}]),
            tmp_path / "upcoming_tier1.parquet",
        ),
    )

    cli.main()

    assert calls == [
        "fetch events", "fetch event 1", "fetch upcoming", "load results",
        "find unresolved", "fetch details 42", "load details None",
        "refresh recent details", "predict upcoming",
    ]
    out = capsys.readouterr().out
    assert "retained 1 official" in out
    assert "1 match details for unresolved Tier-1 teams" in out
    assert "Recent Tier-1 details: 0 fetched, 1 failed (of 1 targets)" in out


def _update_event_fixtures():
    return [
        {"event_id": 1, "title": "VCT Creator Showdown 2027"},
        {"event_id": 2, "title": "Valorant Champions 2026"},
        {"event_id": 3, "title": "VCT Off//Season 2026"},
        {"event_id": 4, "title": "Red Bull Home Ground"},
    ]


def test_update_warns_for_untiered_vct_title_on_success(monkeypatch, tmp_path, capsys):
    from vct_quant.ingest import vlrgg

    monkeypatch.setattr(sys, "argv", ["vct", "update"])
    monkeypatch.setattr(vlrgg, "fetch_events", lambda page: {
        "data": {"segments": _update_event_fixtures()}
    })
    monkeypatch.setattr(vlrgg, "fetch_event_matches", lambda event_id: {})
    monkeypatch.setattr(vlrgg, "fetch_upcoming_matches", lambda: {"data": {"segments": []}})
    monkeypatch.setattr(normalize, "load_vlrgg_match_results", lambda: "loaded")
    monkeypatch.setattr(normalize, "unresolved_team_detail_targets", lambda: [])
    monkeypatch.setattr(recent_details, "refresh_recent_details", lambda: {
        "targets": 0, "fetched": 0, "failed": 0, "loaded": 0,
    })
    monkeypatch.setattr(cli, "_materialize_upcoming", lambda data: (
        pd.DataFrame(), tmp_path / "upcoming_tier1.parquet",
    ))

    cli.main()

    warning_lines = [line for line in capsys.readouterr().out.splitlines()
                     if "WARNING:" in line]
    assert warning_lines == [
        "WARNING: VCT-branded event has no tier and is skipped: "
        "'VCT Creator Showdown 2027' (extend etl/events.py)"
    ]


@pytest.mark.parametrize("failed_fetch", ["event_matches", "upcoming"])
def test_update_warns_before_later_fetch_failure_without_writes(
    monkeypatch, capsys, failed_fetch,
):
    from vct_quant.ingest import vlrgg

    calls = []
    monkeypatch.setattr(sys, "argv", ["vct", "update"])
    monkeypatch.setattr(vlrgg, "fetch_events", lambda page: {
        "data": {"segments": _update_event_fixtures()}
    })

    def fetch_event_matches(event_id):
        calls.append(f"event_matches:{event_id}")
        if failed_fetch == "event_matches":
            raise ValueError("bad event matches feed")

    def fetch_upcoming_matches():
        calls.append("upcoming")
        if failed_fetch == "upcoming":
            raise ValueError("bad upcoming feed")
        return {"data": {"segments": []}}

    monkeypatch.setattr(vlrgg, "fetch_event_matches", fetch_event_matches)
    monkeypatch.setattr(vlrgg, "fetch_upcoming_matches", fetch_upcoming_matches)
    monkeypatch.setattr(normalize, "load_vlrgg_match_results",
                        lambda: calls.append("load results"))
    monkeypatch.setattr(cli, "_materialize_upcoming",
                        lambda data: calls.append("write forecasts"))

    with pytest.raises(ValueError, match="bad .* feed"):
        cli.main()

    output = capsys.readouterr().out
    assert output.splitlines() == [
        "WARNING: VCT-branded event has no tier and is skipped: "
        "'VCT Creator Showdown 2027' (extend etl/events.py)"
    ]
    assert "load results" not in calls
    assert "write forecasts" not in calls


@pytest.mark.parametrize("failed_source", ["events", "event_matches", "upcoming"])
def test_update_source_failure_precedes_database_and_forecast_writes(monkeypatch, failed_source):
    from vct_quant.ingest import vlrgg

    calls = []
    monkeypatch.setattr(sys, "argv", ["vct", "update"])

    def fetch(name, result):
        calls.append(name)
        if name == failed_source:
            raise ValueError(f"bad {name} feed")
        return result

    monkeypatch.setattr(vlrgg, "fetch_events", lambda page: fetch("events", {
        "data": {"segments": [{"event_id": 1, "title": "Valorant Champions 2026"}]}
    }))
    monkeypatch.setattr(vlrgg, "fetch_event_matches", lambda event_id: fetch("event_matches", {}))
    monkeypatch.setattr(vlrgg, "fetch_upcoming_matches", lambda: fetch("upcoming", {}))
    monkeypatch.setattr(normalize, "load_vlrgg_match_results",
                        lambda: calls.append("load results"))
    monkeypatch.setattr(cli, "_materialize_upcoming",
                        lambda data: calls.append("write forecasts"))

    with pytest.raises(ValueError, match="bad .* feed"):
        cli.main()
    assert "load results" not in calls
    assert "write forecasts" not in calls


def test_prediction_prints_cached_match(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(cli, "_refresh_prediction", lambda match_id: pd.DataFrame())
    monkeypatch.setattr(sys, "argv", ["vct", "prediction", "698904"])
    pd.DataFrame([{
        "match_id": 698904,
        "event_name": "VCT 2026: Pacific Stage 2",
        "event_series": "Group Stage: Week 3",
        "team_a_name": "Team Secret",
        "team_b_name": "Paper Rex",
        "p_team_a_win": 0.123,
        "p_team_b_win": 0.877,
        "scheduled_at": "2026-07-31 08:00:00+00:00",
        "ratings_through_match_id": 712823,
        "vlr_url": "https://www.vlr.gg/698904/example",
    }]).to_parquet(tmp_path / "upcoming_tier1.parquet", index=False)

    cli.main()

    output = capsys.readouterr().out
    assert "Team Secret: 12.3%" in output
    assert "Paper Rex: 87.7%" in output
    assert "Exact score (Bo3):" in output
    assert "Expected maps:" in output


def test_prediction_falls_back_to_direct_match_details(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["vct", "prediction", "706376"])
    from vct_quant.ingest import vlrgg

    monkeypatch.setattr(vlrgg, "fetch_match_details", lambda match_id: {"id": match_id})
    monkeypatch.setattr(cli, "_predict_match_details", lambda data: pd.DataFrame([{
        "match_id": 706376,
        "event_name": "VCT 2026: Americas Stage 2",
        "event_series": "Group Stage: Week 4",
        "best_of": 3,
        "team_a_name": "KRÜ Esports",
        "team_b_name": "Sentinels",
        "p_team_a_win": 0.4,
        "p_team_b_win": 0.6,
        "scheduled_at": "Saturday, August 8 5:00 PM EDT",
        "ratings_through_match_id": 712823,
        "vlr_url": "https://www.vlr.gg/706376",
    }]))

    cli.main()

    assert "KRÜ Esports: 40.0%" in capsys.readouterr().out


def test_prediction_automatically_uses_announced_maps(monkeypatch, tmp_path, capsys):
    applied = []
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["vct", "predict", "1", "--json"])
    monkeypatch.setattr(cli, "_refresh_prediction", lambda match_id: pd.DataFrame([{
        "match_id": 1,
        "event_name": "VCT 2026: Americas Stage 2",
        "event_series": "Group Stage",
        "best_of": 3,
        "map_picks": ["Lotus", "Haven", "Ascent"],
        "team_a_name": "Alpha",
        "team_b_name": "Bravo",
        "p_team_a_win": 0.5,
        "p_team_b_win": 0.5,
        "scheduled_at": "soon",
        "ratings_through_match_id": 1,
        "vlr_url": "https://www.vlr.gg/1",
    }]))

    def apply_maps(fixtures, maps):
        applied.extend(maps)
        out = fixtures.copy()
        out["map_predictions"] = [[]]
        return out

    monkeypatch.setattr(build, "add_map_predictions", apply_maps)

    cli.main()

    assert applied == ["Lotus", "Haven", "Ascent"]
    assert json.loads(capsys.readouterr().out)["match_id"] == 1


def test_predictions_emits_json(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["vct", "predictions", "--json"])
    pd.DataFrame([{
        "match_id": 698904,
        "scheduled_at": "2026-07-31 08:00:00+00:00",
        "event_name": "VCT 2026: Pacific Stage 2",
        "team_a_name": "Team Secret",
        "team_b_name": "Paper Rex",
        "p_team_a_win": 0.123,
        "p_team_b_win": 0.877,
    }]).to_parquet(tmp_path / "upcoming_tier1.parquet", index=False)

    cli.main()

    assert json.loads(capsys.readouterr().out)[0]["match_id"] == 698904


def test_ranking_respects_top_and_emits_json(monkeypatch, capsys):
    monkeypatch.setattr(build, "current_rankings", lambda: pd.DataFrame([
        {"rank": 1, "season": 2026, "team_name": "Alpha", "elo": 1600.0,
         "season_matches": 3, "last_match_id": 2},
        {"rank": 2, "season": 2026, "team_name": "Bravo", "elo": 1500.0,
         "season_matches": 3, "last_match_id": 2},
    ]))
    monkeypatch.setattr(sys, "argv", ["vct", "ranking", "--top", "1", "--json"])

    cli.main()

    assert [row["team_name"] for row in json.loads(capsys.readouterr().out)] == ["Alpha"]


def test_log_predictions_appends_known_pairings(tmp_path):
    path = tmp_path / "prediction_log.parquet"
    fixtures = pd.DataFrame([
        {"match_id": 1, "team_a_name": "G2 Esports", "team_b_name": "TYLOO",
         "p_team_a_win": 0.68, "score_probabilities": {"2-0": 0.4}},
        {"match_id": 2, "team_a_name": "TBD", "team_b_name": "TBD",
         "p_team_a_win": 0.5, "score_probabilities": {"2-0": 0.25}},
    ])

    cli._log_predictions(fixtures, path)
    cli._log_predictions(fixtures, path)

    log = pd.read_parquet(path)
    assert log.match_id.tolist() == [1, 1]
    assert "predicted_at" in log.columns
