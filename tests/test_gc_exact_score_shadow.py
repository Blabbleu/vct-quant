import pandas as pd
import pytest

from vct_quant import cli


def fixture(**changes):
    row = dict(match_id=1, team_a_name="Alpha", team_b_name="Beta",
               team_a_key="name:alpha", team_b_key="name:beta", tier=3, best_of=3,
               scheduled_at="2099-01-01T00:00:00Z", p_team_a_win=0.6)
    row.update(changes)
    return row


def test_prospective_shadow_is_appended(tmp_path):
    path = tmp_path / "log.parquet"
    frame = pd.DataFrame([fixture()])
    before = frame.copy(deep=True)
    cli._log_predictions(frame, path)
    log = pd.read_parquet(path)
    assert log.loc[0, "p_gc_c_series_a"] == 0.6
    assert log.loc[0, "p_gc_c_2_0"] + log.loc[0, "p_gc_c_2_1"] == pytest.approx(0.6)
    pd.testing.assert_frame_equal(frame, before)


def test_candidate_parity_boundaries_and_side_swap():
    from research.exact_score_dependence import candidate_c
    from vct_quant.features.ratings import series_score_probabilities
    from vct_quant.gc_exact_score_shadow import score_fields

    for probability in (0, 0.001, 0.1, 0.5, 0.8, 0.999, 1):
        fields = score_fields(probability)
        base = series_score_probabilities(probability, 3)
        for score in ("2-0", "2-1", "1-2", "0-2"):
            suffix = score.replace("-", "_")
            assert fields[f"p_gc_ind_{suffix}"] == pytest.approx(base[score], abs=1e-12)
            if 0 < probability < 1:
                assert fields[f"p_gc_c_{suffix}"] == pytest.approx(candidate_c(probability, 3, 0.8527399250965219)[score])
        assert fields["p_gc_c_2_0"] + fields["p_gc_c_2_1"] == pytest.approx(probability)
        assert sum(fields[f"p_gc_c_{score}"] for score in ("2_0", "2_1", "1_2", "0_2")) == pytest.approx(1)
        swapped = score_fields(1 - probability)
        assert fields["p_gc_c_2_0"] == pytest.approx(swapped["p_gc_c_0_2"])
        assert fields["p_gc_c_2_1"] == pytest.approx(swapped["p_gc_c_1_2"])
    for invalid in (None, float("nan"), float("inf"), -0.1, 1.1, "0.5", True):
        assert score_fields(invalid) is None


def test_append_gates_and_preserves_history(tmp_path):
    path = tmp_path / "log.parquet"
    old = pd.DataFrame([fixture(match_id=10, scheduled_at="2020-01-01T00:00:00Z", marker="historic"),
                        fixture(match_id=10, scheduled_at="2020-01-02T00:00:00Z", marker="duplicate")])
    old.to_parquet(path, index=False)
    rows = [fixture(match_id=10), fixture(match_id=11),
            fixture(match_id=12, tier=1), fixture(match_id=13, best_of=5),
            fixture(match_id=14, scheduled_at=None), fixture(match_id=15, scheduled_at="invalid"),
            fixture(match_id=16, scheduled_at="2020-01-01T00:00:00Z"),
            fixture(match_id=17, p_team_a_win=float("nan")), fixture(match_id=18, team_a_key=None),
            fixture(match_id=None), fixture(match_id=19, team_a_name="TBD"),
            fixture(match_id=20), fixture(match_id=20, scheduled_at="2020-01-01T00:00:00Z")]
    frame = pd.DataFrame(rows)
    before = frame.copy(deep=True)
    cli._log_predictions(frame, path)
    result = pd.read_parquet(path)
    pd.testing.assert_frame_equal(frame, before)
    pd.testing.assert_frame_equal(result.loc[:1, old.columns].reset_index(drop=True), old, check_dtype=False)
    assert result.loc[:1, "p_gc_c_2_0"].isna().all()
    assert result.loc[result.p_gc_c_2_0.notna(), "match_id"].tolist() == [11]
    assert 19 not in result.match_id.values
    assert len(result) == len(old) + len(rows) - 1
    selected = result[result.match_id == 11].iloc[0]
    assert selected.p_gc_c_series_a == 0.6
    assert selected.gc_c_theta == 0.8527399250965219
    assert selected.gc_c_version == "gc-bo3-c-v1"
    assert sum(selected[f"p_gc_ind_{score}"] for score in ("2_0", "2_1", "1_2", "0_2")) == pytest.approx(1)
    assert result.iloc[2:].predicted_at.nunique() == 1
