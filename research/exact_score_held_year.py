"""Frozen part 2: offline conditional exact-score research, no forecast writes.

Use ``python -m research.exact_score_held_year register`` before ``score``.
Both commands refuse to overwrite their evidence. Tests use synthetic rows only.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
import pandas as pd

from research.exact_score_dependence import (
    POOLS, SCORES, candidate_c, conditional_loss, fit_theta, independent,
    load_snapshot, paired_t, series_loss,
)
from vct_quant import db
from vct_quant.config import DB_PATH
from vct_quant.features.build import match_sequence

CELLS = (("Tier 1", 3), ("Tier 2", 3), ("Tier 2", 5), ("GC", 3))
YEARS = (2025, 2026)
ORIGINAL = Path("docs/research/2026-10-19-exact-score-dependence.md")
REGISTRATION = Path("docs/research/2026-12-08-exact-score-execution.md")
OUTPUT = Path("docs/research/2026-12-08-exact-score-run.json")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def frozen_rule() -> str:
    text = ORIGINAL.read_text()
    return text[text.index("## Part 2 trial"):text.index("## Part 1 tuning-year results")]


def cell_rows(frame: pd.DataFrame, pool: str, best_of: int) -> pd.DataFrame:
    return frame.loc[frame.pool.eq(pool) & frame.best_of.eq(best_of)]


def eligibility_counts(frame: pd.DataFrame) -> list[dict]:
    return [{"pool": pool, "best_of": bo,
             "tuning_n": len(cell_rows(frame.loc[frame.year.le(2024)], pool, bo)),
             **{str(y): len(cell_rows(frame.loc[frame.year.eq(y)], pool, bo)) for y in YEARS}}
            for pool in POOLS for bo in (3, 5)]


def fit_cell(tuning: pd.DataFrame) -> float:
    """Guard the reused bounded optimizer before it can inspect any label."""
    if tuning.year.isna().any() or tuning.year.gt(2024).any():
        raise ValueError("fit accepts only years through 2024")
    if tuning.empty or len(tuning[['pool', 'best_of']].drop_duplicates()) != 1:
        raise ValueError("fit requires one nonempty pool/format cell")
    if (tuning.pool.iloc[0], int(tuning.best_of.iloc[0])) not in CELLS:
        raise ValueError("cell excluded by frozen registration")
    return fit_theta(tuning)


def fit_cells(eligible: pd.DataFrame) -> dict:
    # Select by time before passing any outcomes to the guarded optimizer.
    tuning = eligible.loc[eligible.year.le(2024)]
    return {(pool, bo): {"n": len(cell_rows(tuning, pool, bo)),
                         "theta": fit_cell(cell_rows(tuning, pool, bo))}
            for pool, bo in CELLS}


def compare_scores(frame: pd.DataFrame, theta: float) -> dict:
    """One paired comparison; full Brier is sum over legal score classes."""
    if frame.empty or len(frame[['pool', 'best_of', 'year']].drop_duplicates()) != 1:
        raise ValueError("score requires one nonempty cell/year")
    pool, bo, year = frame[['pool', 'best_of', 'year']].iloc[0]
    bo = int(bo)
    if (pool, bo) not in CELLS or year not in YEARS:
        raise ValueError("cell/year excluded by frozen registration")
    keys = SCORES[bo]
    conditional, full, metrics = {}, {}, {}
    for name in ('independent', 'C'):
        distributions, cond, total = [], [], []
        for row in frame.itertuples(index=False):
            d = (independent(row.p_a_win, bo) if name == 'independent'
                 else candidate_c(row.p_a_win, bo, theta))
            win_mass = sum(v for k, v in d.items() if int(k.split('-')[0]) > int(k.split('-')[1]))
            if not math.isclose(sum(d.values()), 1, abs_tol=1e-12, rel_tol=0) or not math.isclose(win_mass, row.p_a_win, abs_tol=1e-12, rel_tol=0):
                raise AssertionError('series probability changed')
            loss = conditional_loss(row.score, row.p_a_win, d)
            cond.append(loss)
            total.append(-math.log(d[row.score]))
            if not math.isclose(total[-1], loss + series_loss(row.score, row.p_a_win), abs_tol=1e-12):
                raise AssertionError('loss decomposition failed')
            distributions.append([d[k] for k in keys])
        probs = np.asarray(distributions)
        observed = np.asarray([[s == k for k in keys] for s in frame.score], dtype=float)
        predicted_sweep = float(probs[:, [0, -1]].sum(axis=1).mean())
        observed_sweep = float(observed[:, [0, -1]].sum(axis=1).mean())
        conditional[name], full[name] = np.asarray(cond), np.asarray(total)
        metrics[name] = {
            'conditional_log_loss': float(np.mean(cond)), 'full_log_loss': float(np.mean(total)),
            'multiclass_brier': float(np.square(probs - observed).sum(axis=1).mean()),
            'predicted_sweep': predicted_sweep, 'observed_sweep': observed_sweep,
            'sweep_gap': abs(predicted_sweep - observed_sweep),
            'scores': {k: {'predicted': float(probs[:, i].mean()),
                           'observed': float(observed[:, i].mean()),
                           'gap': float(abs(probs[:, i].mean() - observed[:, i].mean()))}
                       for i, k in enumerate(keys)},
        }
    differences = conditional['independent'] - conditional['C']
    np.testing.assert_allclose(differences, full['independent'] - full['C'], atol=1e-12, rtol=0)
    return {'year': int(year), 'n': len(frame), 'models': metrics,
            'mean_loss_gain': float(differences.mean()),
            'paired_t': paired_t(conditional['independent'], conditional['C'])}


def verdict(years: list[dict]) -> str:
    if len(years) != 2 or {r['year'] for r in years} != set(YEARS):
        return 'NOT PROVEN'
    return ('WIN' if all(r['n'] >= 100 and r['paired_t'] > 2 and
                        r['models']['C']['sweep_gap'] <= r['models']['independent']['sweep_gap']
                        for r in years) else 'NOT PROVEN')


def metadata_audit() -> dict:
    """Count canonical evidence, including rows skipped by production replay.

    These descriptive flags never exclude an outcome or alter replay.
    No sweep or absent map detail is classified as a confirmed walkover.
    """
    con = db.connect(read_only=True)
    try:
        full = pd.concat([match_sequence(con, tiers=t, skip_unscored=False)
                          for t in ((1, 2), (3,))], ignore_index=True)
        metadata = con.execute('SELECT match_id, status, event_series, map_vetos, vlr_url, source_response_id FROM match').df()
        maps = con.execute('SELECT DISTINCT match_id FROM match_map').df().match_id
        response_counts = con.execute('SELECT count(*), count(response_body) FROM api_response').fetchone()
    finally:
        con.close()
    full = full.merge(metadata, on='match_id', validate='one_to_one')
    full['pool'] = full.tier.map({1: 'Tier 1', 2: 'Tier 2', 3: 'GC'})
    text_cols = ['status', 'event_series', 'map_vetos', 'vlr_url']
    marker = re.compile(r'(?i)\b(?:walk[\s_-]*over|forfeit(?:ed)?|w[/.]o)\b')
    full['explicit_text_marker'] = full[text_cols].fillna('').apply(lambda r: any(marker.search(str(v)) for v in r), axis=1)
    full['missing_series_score'] = full.maps_a.isna() | full.maps_b.isna()
    full['zero_zero_no_winner'] = full.maps_a.eq(0) & full.maps_b.eq(0) & full.score_a.eq(.5)
    full['no_map_detail'] = ~full.match_id.isin(maps)
    full['linked_response'] = full.source_response_id.notna()
    flags = ['explicit_text_marker', 'missing_series_score', 'zero_zero_no_winner', 'no_map_detail', 'linked_response']
    rows = []
    for (pool, year), group in full.groupby(['pool', 'year'], dropna=False):
        rows.append({'pool': pool, 'year': None if pd.isna(year) else int(year), 'n': len(group),
                     **{f: int(group[f].sum()) for f in flags}})
    return {'provenance': 'Read-only worker DuckDB: match_sequence(skip_unscored=False), match text fields status/event_series/map_vetos/vlr_url, match_team series scores and winner flags, match_map IDs, api_response coverage. Counts overlap; no archive or network consulted.',
            'limitations': 'No dedicated walkover/forfeit field. Text markers are forfeit-looking metadata, not verified walkovers. Missing series scores, zero-zero/no-winner, and absent map details are distinct coverage indicators, not confirmed forfeits. No exclusions or sensitivity variants.',
            'api_response_rows': int(response_counts[0]), 'api_response_bodies': int(response_counts[1]),
            'rows': rows,
            'text_marker_match_ids': full.loc[full.explicit_text_marker, 'match_id'].astype(int).tolist()}


def register() -> None:
    if REGISTRATION.exists() or OUTPUT.exists():
        raise FileExistsError('registration/run already exists')
    eligible, drops = load_snapshot()  # full replay equality; counts only, no held loss
    manifest = {'registered_at': now(), 'database_sha256': digest(Path(DB_PATH)),
                'original_sha256': digest(ORIGINAL), 'part1_code_sha256': digest(Path('research/exact_score_dependence.py')),
                'cells': [list(c) for c in CELLS], 'years': list(YEARS),
                'counts': eligibility_counts(eligible), 'filter_counts': drops.to_dict(orient='records')}
    text = ('# Exact-score part 2 execution registration — 2026-12-08\n\n'
            'Written before any real 2025/2026 outcome scoring in this continuation. '
            'The original registration and part 1 results remain unchanged.\n\n'
            'Execute only Tier 1 Bo3, Tier 2 Bo3, Tier 2 Bo5 and GC Bo3. '
            'Exclude Tier 1 Bo5 and GC Bo5 from outcome scoring regardless of snapshot growth. '
            'Fit one theta per chosen cell on eligible years <=2024 with the existing bounded optimizer. '
            'Score that one candidate once per held year, 2025 and 2026 separately, with no refit. '
            'Use the unchanged part 1 load_snapshot full ordered replay, assert_elo_equality and filter_legal_scores. '
            'Conditional log loss is primary; report full log loss, sum-over-classes Brier, paired t, '
            'sweep rates/gaps and each legal-score gap; per-score gaps are descriptive. '
            'No alternate held-year variants or outcome-selected exclusions. '
            'This is the frozen raw-Elo conditional baseline; current Tier 1 live primary is the fast/slow ensemble since 1ec45a3. '
            'The already-consulted historical years are not a pristine prospective holdout. '
            'Qualifying evidence only warrants a later owner ask for a shadow exact-score column. '
            'No primary, ledger, go-live, deployment or scheduled matchday recovery is authorized.\n\n'
            '## Original frozen part 2 rule (verbatim)\n\n' + frozen_rule() +
            '\n## Execution manifest (eligibility counts only)\n\n```json\n' + json.dumps(manifest, indent=2) + '\n```\n')
    with REGISTRATION.open('x') as stream:
        stream.write(text)
    print(f'Registered {REGISTRATION}; sha256={digest(REGISTRATION)}')
    print(json.dumps(manifest, indent=2))


def score() -> None:
    text = REGISTRATION.read_text()
    manifest = json.loads(text.split('```json\n')[1].split('\n```')[0])
    if frozen_rule() not in text or manifest['original_sha256'] != digest(ORIGINAL):
        raise ValueError('original registration changed')
    if manifest['part1_code_sha256'] != digest(Path('research/exact_score_dependence.py')):
        raise ValueError('part 1 implementation changed')
    if manifest['database_sha256'] != digest(Path(DB_PATH)) or manifest['cells'] != [list(c) for c in CELLS] or manifest['years'] != list(YEARS):
        raise ValueError('snapshot or frozen split changed')
    eligible, _ = load_snapshot()
    if eligibility_counts(eligible) != manifest['counts']:
        raise ValueError('eligibility counts changed')
    if any(c[str(y)] < 100 for c in manifest['counts'] if (c['pool'], c['best_of']) in CELLS for y in YEARS):
        raise ValueError('frozen selected cell no longer qualifies; no replacement permitted')
    fitted = fit_cells(eligible)
    audit = metadata_audit()
    # Claim the run before reading held losses. A failed run leaves evidence and
    # refuses retry, requiring explicit investigation rather than silent rescoring.
    with OUTPUT.open('x') as stream:
        result = {'started_at': now(), 'registration_sha256': digest(REGISTRATION),
                  'registered_at': manifest['registered_at'], 'database_sha256': manifest['database_sha256'],
                  'command': 'PYTHONPATH=src:. /opt/proj/venv/bin/python -m research.exact_score_held_year score',
                  'baseline': 'frozen raw-Elo conditional baseline; not the current Tier 1 live primary',
                  'metadata_audit': audit, 'cells': []}
        json.dump({'status': 'started', **result}, stream, indent=2)
        stream.flush()
        for pool, bo in CELLS:
            cell = cell_rows(eligible, pool, bo)
            fit = fitted[(pool, bo)]
            years = [compare_scores(cell.loc[cell.year.eq(y)], fit['theta']) for y in YEARS]
            result['cells'].append({'pool': pool, 'best_of': bo, 'tuning_n': fit['n'],
                                    'theta': fit['theta'], 'years': years, 'verdict': verdict(years)})
        result['completed_at'] = now()
        stream.seek(0)
        json.dump({'status': 'completed', **result}, stream, indent=2, allow_nan=False)
        stream.truncate()
    print(OUTPUT.read_text())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('register', 'score'))
    args = parser.parse_args()
    (register if args.action == 'register' else score)()


if __name__ == '__main__':
    main()
