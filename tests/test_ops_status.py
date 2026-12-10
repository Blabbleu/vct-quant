"""Ops panel: data freshness and matchday refresh health, read-only."""
from datetime import datetime, timezone
import json
import os
import subprocess
import sys

import duckdb
import pandas as pd
import pytest

from vct_quant import db, ops_status
from vct_quant.ops_status import (
    newest_raw, parse_matchday_log, prediction_log_status, summarize_runs,
)

NOW = datetime(2026, 9, 26, 6, 0, tzinfo=timezone.utc)

OK_RUN = """=== 2026-09-26T02:15:01Z
Refreshed 15 recent official events
Inserted:
  event metadata upserted          2,034
Fetched 18 upcoming entries; retained 18 official -> /x/upcoming_tier1.parquet
n = 6
log loss 0.5837   (backtest 0.6567, coin flip 0.6931)
"""

GRADING_FAILURE = """=== 2026-09-26T05:15:01Z
vlrggapi root healthy
Fetched 18 upcoming entries; retained 17 official -> p
n = 6
WARNING: example warning
  prediction grading failed; update succeeded
"""


@pytest.fixture
def status_files(tmp_path, monkeypatch):
    database = tmp_path / "status.duckdb"
    raw = tmp_path / "raw"
    raw.mkdir()
    processed = tmp_path / "processed"
    processed.mkdir()
    (raw / "match_upcoming_20260926T021519Z.json").write_text("{}")
    matchday = tmp_path / "matchday.log"
    matchday.write_text(OK_RUN)
    pd.DataFrame({"match_id": [1], "predicted_at": pd.to_datetime(["2026-09-26T02:15Z"], utc=True),
                  "scheduled_at": pd.to_datetime(["2026-09-26T08:00Z"], utc=True)}).to_parquet(
                      processed / "prediction_log.parquet")
    monkeypatch.setenv("VCT_MATCHDAY_LOG", str(matchday))
    monkeypatch.setattr(ops_status, "DB_PATH", database)
    monkeypatch.setattr(db, "DB_PATH", database)
    monkeypatch.setattr(ops_status, "RAW_VLRGG_DIR", raw)
    monkeypatch.setattr(ops_status, "RAW_POLYMARKET_DIR", tmp_path / "missing")
    monkeypatch.setattr(ops_status, "PROCESSED_DIR", processed)
    return database


def assert_lock_payload(payload):
    assert payload["generated_at"] == NOW.isoformat()
    assert payload["matchday"]["status"] == "ok"
    assert payload["matchday"]["last_run"]["upcoming_retained"] == 18
    assert payload["sources"]["upcoming"]["fetched_at"] == "2026-09-26T02:15:19+00:00"
    assert payload["prediction_log"]["rows"] == 1
    assert payload["database"] == {"modified_at": "2026-09-26T04:00:00+00:00", "age_hours": 2.0,
                                   "matches": None, "latest_completed_on": None, "latest_seen_at": None}
    json.dumps(payload, allow_nan=False)


def test_build_writer_lock_preserves_other_status(status_files, monkeypatch):
    status_files.touch()
    os.utime(status_files, (NOW.timestamp() - 7200, NOW.timestamp() - 7200))
    def locked(*, read_only):
        assert read_only is True
        raise duckdb.IOException('IO Error: Could not set lock on file "test": Conflicting lock is held in writer (PID 42).')
    monkeypatch.setattr(db, "connect", locked)
    assert_lock_payload(ops_status.build(NOW))


def test_build_real_cross_process_writer_lock(status_files):
    with duckdb.connect(str(status_files)) as connection:
        connection.execute("CREATE TABLE match (completed_at TIMESTAMP, last_seen_at TIMESTAMPTZ)")
    writer = subprocess.Popen([sys.executable, "-u", "-c",
        "import duckdb, sys; con = duckdb.connect(sys.argv[1]); print('ready', flush=True); sys.stdin.readline(); con.close()",
        str(status_files)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert writer.stdout.readline().strip() == "ready"
        os.utime(status_files, (NOW.timestamp() - 7200, NOW.timestamp() - 7200))
        assert_lock_payload(ops_status.build(NOW))
    finally:
        writer.communicate(input="\n", timeout=10)
    assert writer.returncode == 0


def test_build_database_success_and_missing(status_files):
    assert ops_status.build(NOW)["database"] == {
        "modified_at": None, "age_hours": None, "matches": None,
        "latest_completed_on": None, "latest_seen_at": None}
    with duckdb.connect(str(status_files)) as connection:
        connection.execute("CREATE TABLE match (completed_at TIMESTAMP, last_seen_at TIMESTAMPTZ)")
        connection.execute("INSERT INTO match VALUES ('2026-09-25 12:00:00', '2026-09-26 01:00:00+00')")
    os.utime(status_files, (NOW.timestamp() - 7200, NOW.timestamp() - 7200))
    assert ops_status.build(NOW)["database"] == {
        "modified_at": "2026-09-26T04:00:00+00:00", "age_hours": 2.0, "matches": 1,
        "latest_completed_on": "2026-09-25", "latest_seen_at": "2026-09-26T01:00:00+00:00"}


@pytest.mark.parametrize("error", [
    duckdb.IOException("IO Error: permission denied"),
    duckdb.IOException('IO Error: Could not set lock on file "test": permission denied'),
    RuntimeError("programmer error"),
])
def test_build_unrelated_connect_failure_propagates(status_files, monkeypatch, error):
    status_files.touch()
    def fail(*, read_only):
        raise error
    monkeypatch.setattr(db, "connect", fail)
    with pytest.raises(type(error)) as caught:
        ops_status.build(NOW)
    assert caught.value is error


def test_build_query_failure_closes_connection(status_files, monkeypatch):
    status_files.touch()
    class BrokenConnection:
        closed = False
        def execute(self, sql):
            raise duckdb.IOException('IO Error: Could not set lock on file "test": Conflicting lock is held in writer')
        def close(self):
            self.closed = True
    connection = BrokenConnection()
    monkeypatch.setattr(db, "connect", lambda *, read_only: connection)
    with pytest.raises(duckdb.IOException):
        ops_status.build(NOW)
    assert connection.closed


def test_grading_failure_overrides_fetch_and_preserves_details():
    run = parse_matchday_log(GRADING_FAILURE)[0]
    assert run["outcome"] == "failed"
    assert run["reason"] == "prediction grading failed; update succeeded"
    assert (run["upcoming_fetched"], run["upcoming_retained"], run["graded_n"]) == (18, 17, 6)
    assert run["warnings"] == ["WARNING: example warning"]
    assert run["api_root"] == "ok"


def test_grading_failure_keeps_recent_success_and_age():
    runs = parse_matchday_log(OK_RUN + GRADING_FAILURE)
    summary = summarize_runs(runs, NOW)
    assert summary["status"] == "degraded"
    assert summary["last_success"] == runs[0]
    assert summary["last_success_age_hours"] == 3.75
    assert summary["last_24h"] == {"ok": 1, "failed": 1}


def test_grading_failure_with_old_or_absent_success_is_stale():
    old = OK_RUN.replace("2026-09-26T02:15:01Z", "2026-09-25T20:15:01Z")
    for text, expected_age in ((old + GRADING_FAILURE, 9.75), (GRADING_FAILURE, None)):
        summary = summarize_runs(parse_matchday_log(text), NOW)
        assert summary["status"] == "stale"
        assert summary["last_success_age_hours"] == expected_age
        assert (summary["last_success"] is None) == (expected_age is None)


def test_optional_refresh_failures_and_similar_grading_text_are_nonfatal():
    text = OK_RUN + """agent icon refresh failed; keeping cached icons
player photo refresh failed; keeping cached photos
search index refresh failed; keeping cached index
prediction grading failed; update succeeded elsewhere
"""
    run = parse_matchday_log(text)[0]
    assert run["outcome"] == "ok"
    assert run["reason"] is None
    assert run["graded_n"] == 6


def test_matchday_log_tracks_api_root_separately_from_feed_health():
    text = (
        "=== 2026-09-26T00:15:01Z\nvlrggapi on :3001 is down; skipping (start it)\n"
        "=== 2026-09-26T02:15:01Z\nvlrggapi root healthy\nevents feed unavailable; skipping update\n"
        "=== 2026-09-26T04:15:01Z\nvlrggapi root healthy\nFetched 1 upcoming entries; retained 1 official -> p\n"
    )
    runs = parse_matchday_log(text)
    assert [run["api_root"] for run in runs] == ["down", "ok", "ok"]
    # Root reachability is not upstream feed health: the middle run proves the distinction.
    assert runs[1]["outcome"] == "skipped"
    assert runs[2]["outcome"] == "ok"


def test_parses_ok_skipped_and_failed_runs_in_order():
    text = (
        "=== 2026-09-25T08:15:01Z\nTraceback (most recent call last):\n"
        "requests.exceptions.HTTPError: 502 Server Error\nvct update failed (attempt 1)\n"
        "Traceback (most recent call last):\nvct update failed (attempt 2)\n"
        + OK_RUN
        + "=== 2026-09-26T04:15:01Z\nevents feed unavailable; skipping update\n"
    )
    runs = parse_matchday_log(text)
    assert [r["outcome"] for r in runs] == ["failed", "ok", "skipped"]
    assert runs[0]["started_at"] == "2026-09-25T08:15:01+00:00"
    assert "502" in runs[0]["reason"]
    assert runs[1]["upcoming_fetched"] == 18 and runs[1]["upcoming_retained"] == 18
    assert runs[1]["graded_n"] == 6
    assert runs[2]["reason"] == "events feed unavailable; skipping update"


def test_retry_that_succeeds_is_ok_and_unfinished_last_block_is_incomplete():
    text = ("=== 2026-09-26T00:15:01Z\nTraceback (most recent call last):\n"
            "vct update failed (attempt 1)\nRefreshed 15 recent official events\n"
            "Fetched 3 upcoming entries; retained 2 official -> p\n"
            "=== 2026-09-26T02:15:01Z\nRefreshed 15 recent official events\n")
    runs = parse_matchday_log(text)
    assert runs[0]["outcome"] == "ok" and runs[0]["upcoming_retained"] == 2
    assert runs[1]["outcome"] == "incomplete"


def test_other_skip_reasons_stop_and_warnings():
    text = ("=== 2026-09-26T00:15:01Z\nvlrggapi on :3001 is down; skipping (start it)\n"
            "=== 2026-09-26T01:15:01Z\nprevious refresh still running; skipping\n"
            "=== 2028-01-01T00:15:01Z\npast 2027-12-31; not refreshing (remove the crontab line)\n"
            "=== 2026-09-26T02:15:01Z\nWARNING: untiered VCT-branded event 'VCT 2027: X'\n"
            "Fetched 1 upcoming entries; retained 1 official -> p\n")
    runs = parse_matchday_log(text)
    assert [r["outcome"] for r in runs] == ["skipped", "skipped", "stopped", "ok"]
    assert runs[3]["warnings"] == ["WARNING: untiered VCT-branded event 'VCT 2027: X'"]


def test_malformed_header_and_empty_log():
    assert parse_matchday_log("") == []
    assert parse_matchday_log("stray line\n=== not-a-date\nFetched 1 upcoming entries; retained 1 official -> p\n") == []


def test_summary_status_ok_degraded_stale_unknown():
    ok = {"started_at": "2026-09-26T04:15:01+00:00", "outcome": "ok"}
    skip = {"started_at": "2026-09-26T05:15:01+00:00", "outcome": "skipped", "reason": "x"}
    old_ok = {"started_at": "2026-09-25T20:15:01+00:00", "outcome": "ok"}
    assert summarize_runs([], NOW)["status"] == "unknown"
    s = summarize_runs([ok], NOW)
    assert s["status"] == "ok" and s["last_success_age_hours"] == 1.75
    s = summarize_runs([ok, skip], NOW)
    assert s["status"] == "degraded" and s["last_run"]["outcome"] == "skipped"
    assert s["last_success"]["started_at"] == ok["started_at"]
    s = summarize_runs([old_ok, skip], NOW)
    assert s["status"] == "stale"
    assert summarize_runs([skip], NOW)["status"] == "stale"
    assert summarize_runs([skip], NOW)["last_success"] is None
    # A run in progress is not treated as a failure.
    running = {"started_at": "2026-09-26T05:59:00+00:00", "outcome": "incomplete"}
    assert summarize_runs([ok, running], NOW)["status"] == "ok"
    # Counts over the trailing 24 hours only.
    assert summarize_runs([old_ok, ok, skip], NOW)["last_24h"] == {"ok": 2, "skipped": 1}


def test_newest_raw_by_filename_timestamp(tmp_path):
    for name in ["match_upcoming_20260926T021519Z.json", "match_upcoming_20260925T221520Z.json",
                 "match_upcoming_20260926T021519Z_0001.json", "events_page001_20260926T001522Z.json",
                 "event_matches_2766_20260926T021530Z.json", "match_details_753454_20260926T021540Z.json",
                 "notes.txt"]:
        (tmp_path / name).write_text("{}")
    got = newest_raw(tmp_path, {"upcoming": "match_upcoming_", "events": "events_page",
                                "details": "match_details_", "missing": "nope_"}, NOW)
    assert got["upcoming"]["fetched_at"] == "2026-09-26T02:15:19+00:00"
    assert got["upcoming"]["files"] == 3
    assert got["upcoming"]["age_hours"] == 3.74
    assert got["events"]["fetched_at"] == "2026-09-26T00:15:22+00:00"
    assert got["details"]["files"] == 1
    assert got["missing"] == {"fetched_at": None, "age_hours": None, "files": 0}
    assert newest_raw(tmp_path / "absent", {"x": "x_"}, NOW)["x"]["files"] == 0


def test_prediction_log_status():
    log = pd.DataFrame({
        "match_id": [1, 1, 2, 3],
        "predicted_at": pd.to_datetime(["2026-09-25T20:15Z", "2026-09-26T02:15Z",
                                        "2026-09-26T02:15Z", "2026-09-26T02:15Z"], utc=True),
        "scheduled_at": pd.to_datetime(["2026-09-26T08:00Z", "2026-09-26T08:00Z",
                                        "2026-09-25T08:00Z", "2026-09-27T09:00Z"], utc=True),
        "tier": [1, 1, 3, 1],
    })
    s = prediction_log_status(log, NOW)
    assert s["rows"] == 4 and s["matches"] == 3
    assert s["last_forecast_at"] == "2026-09-26T02:15:00+00:00"
    assert s["upcoming_matches"] == 2
    assert s["next_scheduled_at"] == "2026-09-26T08:00:00+00:00"
    assert prediction_log_status(pd.DataFrame(), NOW) == {
        "rows": 0, "matches": 0, "last_forecast_at": None, "age_hours": None,
        "upcoming_matches": 0, "next_scheduled_at": None}
