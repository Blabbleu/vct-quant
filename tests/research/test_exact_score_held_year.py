"""Synthetic fixtures only: never score the worker snapshot in tests."""
import copy
import math

import numpy as np
import pandas as pd
import pytest

from research.exact_score_dependence import (
    assert_elo_equality, candidate_c, filter_legal_scores, independent, paired_t,
)
from research.exact_score_held_year import (
    CELLS, compare_scores, eligibility_counts, fit_cell, fit_cells, verdict,
)


def fixture():
    rows = []
    for pool, bo in CELLS:
        for year in (2023, 2024, 2025, 2026):
            wins = bo // 2 + 1
            for i in range(4):
                a, b = ((wins, 0) if i < 3 else (wins - 1, wins))
                rows.append(dict(match_id=len(rows) + 1, pool=pool, year=year,
                                 best_of=bo, maps_a=a, maps_b=b,
                                 score_a=float(a > b), p_a_win=.5))
    return filter_legal_scores(pd.DataFrame(rows))[0]


def test_temporal_fit_isolation_future_labels_mutate():
    original = fixture()
    mutated = original.copy(deep=True)
    future = mutated.year.ge(2025)
    mutated.loc[future, 'score'] = 'INVALID FUTURE LABEL'
    mutated.loc[future, ['maps_a', 'maps_b', 'score_a', 'p_a_win']] = np.nan
    assert fit_cells(original) == fit_cells(mutated)
    assert all(-2 <= d['theta'] <= 2 and d['n'] == 8 for d in fit_cells(original).values())


def test_future_replay_changes_cannot_change_tuning_fit():
    sequence = pd.DataFrame(dict(match_id=[1, 2, 3, 4], team_a=['a'] * 4,
                                 team_b=['b'] * 4, tier=[1] * 4,
                                 signal=[1., 0., 1., 0.], year=[2023, 2024, 2025, 2026]))
    changed = sequence.copy()
    changed.loc[changed.year.ge(2025), 'signal'] = [0., 1.]
    probabilities = [assert_elo_equality(s) for s in (sequence, changed)]
    assert probabilities[0][-1] != probabilities[1][-1]
    tuning = fixture().query("pool == 'Tier 1' and year <= 2024").iloc[:2].copy()
    fits = []
    for p in probabilities:
        tuning['p_a_win'] = p[:2]
        fits.append(fit_cell(tuning))
    assert fits[0] == fits[1]


@pytest.mark.parametrize('year', [2025, 2026, None])
def test_fit_refuses_any_future_or_unknown_year_before_label_access(year):
    # Labels intentionally absent: temporal rejection must happen first.
    with pytest.raises(ValueError, match='through 2024'):
        fit_cell(pd.DataFrame({'year': [2024, year]}))


def test_frozen_cell_eligibility_and_refusal():
    frame = fixture()
    excluded = frame.query("pool == 'Tier 2' and best_of == 5").assign(pool='GC')
    expanded = pd.concat([frame, excluded])
    counts = eligibility_counts(expanded)
    assert next(c for c in counts if c['pool'] == 'GC' and c['best_of'] == 5)['2025'] == 4
    assert set(fit_cells(expanded)) == set(CELLS)
    with pytest.raises(ValueError, match='excluded'):
        fit_cell(excluded.loc[excluded.year.le(2024)])
    with pytest.raises(ValueError, match='excluded'):
        compare_scores(excluded.loc[excluded.year.eq(2025)], .4)
    with pytest.raises(ValueError):
        fit_cell(frame.loc[frame.year.le(2024)])


def test_paired_sign_decomposition_and_metric_oracle():
    rows = fixture().query("pool == 'Tier 1' and year == 2025")
    result = compare_scores(rows, math.log(3))
    base, cand = [result['models'][k] for k in ('independent', 'C')]
    # At p=.5, baseline each legal score=.25; candidate sweeps=.375,
    # nonsweeps=.125. Three sweeps, one nonsweep in this fixture.
    expected = -(3 * math.log(.75) + math.log(.25)) / 4
    assert base['conditional_log_loss'] == pytest.approx(math.log(2))
    assert cand['conditional_log_loss'] == pytest.approx(expected)
    for metric in (base, cand):
        assert metric['full_log_loss'] == pytest.approx(metric['conditional_log_loss'] + math.log(2))
        assert metric['observed_sweep'] == .75
    assert base['multiclass_brier'] == pytest.approx(.75)
    oracle = np.mean([sum((p - float(k == score)) ** 2 for k, p in
                          {'2-0': .375, '2-1': .125, '1-2': .125, '0-2': .375}.items())
                      for score in rows.score])
    assert cand['multiclass_brier'] == pytest.approx(oracle)
    assert cand['sweep_gap'] == pytest.approx(0)
    assert cand['scores']['2-0']['gap'] == pytest.approx(.375)
    differences = np.array([math.log(1.5)] * 3 + [math.log(.5)])
    assert result['paired_t'] == pytest.approx(differences.mean() / (differences.std(ddof=1) / 2))
    assert result['paired_t'] > 0
    assert paired_t(np.zeros(4), differences) == pytest.approx(-result['paired_t'])
    assert compare_scores(rows, -math.log(3))['paired_t'] < 0


def year_result(year, t=3, candidate_gap=.01, baseline_gap=.02):
    return {'year': year, 'n': 100, 'paired_t': t,
            'models': {'C': {'sweep_gap': candidate_gap},
                       'independent': {'sweep_gap': baseline_gap}}}


def test_both_year_verdict_strict_threshold_calibration_veto():
    good = [year_result(2025), year_result(2026)]
    assert verdict(good) == 'WIN'
    for year_idx in (0, 1):
        for t in (2., -3., float('nan')):
            bad = copy.deepcopy(good)
            bad[year_idx]['paired_t'] = t
            assert verdict(bad) == 'NOT PROVEN'
        bad = copy.deepcopy(good)
        bad[year_idx]['models']['C']['sweep_gap'] = .0200001
        assert verdict(bad) == 'NOT PROVEN'
        bad[year_idx]['models']['C']['sweep_gap'] = .02
        assert verdict(bad) == 'WIN'  # equal gap allowed
    assert verdict(good[:1]) == 'NOT PROVEN'
    assert verdict([good[0], good[0]]) == 'NOT PROVEN'
    assert verdict([year_result(2025), {**year_result(2026), 'n': 99}]) == 'NOT PROVEN'


@pytest.mark.parametrize('bo', [3, 5])
def test_distribution_mass_invariance_both_winners_and_bo5_rest_ratio(bo):
    for p in (.001, .1, .5, .9, .999):
        for theta in (-2, -.8, 0, .9, 2):
            dist = candidate_c(p, bo, theta)
            base = independent(p, bo)
            assert set(dist) == set(base)
            assert all(v > 0 for v in dist.values())
            assert sum(dist.values()) == pytest.approx(1, abs=1e-12)
            for a_winner, mass in ((True, p), (False, 1-p)):
                keys = [k for k in dist if (int(k[0]) > int(k[-1])) == a_winner]
                assert sum(dist[k] for k in keys) == pytest.approx(mass, abs=1e-12)
                if bo == 5:
                    wins = 3
                    rest = [f'{wins}-{i}' if a_winner else f'{i}-{wins}' for i in (1, 2)]
                    assert dist[rest[0]] / dist[rest[1]] == pytest.approx(base[rest[0]] / base[rest[1]])
