"""Frozen prospective GC Bo3 exact-score logging, independent of forecasting."""
import math
from numbers import Real

import pandas as pd

from .features.ratings import series_score_probabilities

THETA = 0.8527399250965219
VERSION = "gc-bo3-c-v1"
SCORES = ("2-0", "2-1", "1-2", "0-2")


def score_fields(probability):
    if isinstance(probability, bool) or not isinstance(probability, Real):
        return None
    probability = float(probability)
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        return None
    base = series_score_probabilities(probability, 3)
    result = {f"p_gc_ind_{score.replace('-', '_')}": base[score] for score in SCORES}
    for mass, shortest, longer in ((probability, "2-0", "2-1"),
                                    (1 - probability, "0-2", "1-2")):
        short, long = base[shortest], base[longer]
        denominator = short * math.exp(THETA) + long
        shifted = (mass if probability in (0, 1) else
                   mass * short * math.exp(THETA) / denominator if denominator else 0.0)
        result[f"p_gc_c_{shortest.replace('-', '_')}"] = shifted
        result[f"p_gc_c_{longer.replace('-', '_')}"] = mass - shifted
    result.update(p_gc_c_series_a=probability, gc_c_theta=THETA, gc_c_version=VERSION)
    return result


def _match_id(value):
    if isinstance(value, bool) or not isinstance(value, Real):
        return None
    if not math.isfinite(value) or value <= 0 or int(value) != value:
        return None
    return int(value)


def _identity(value):
    return isinstance(value, str) and bool(value.strip()) and value.strip().casefold() not in {"tbd", "none", "nan", "name:", "name:tbd"}


def add_shadow(rows, batch, previous, predicted_at):
    """Populate only eligible new rows; never alter either input frame."""
    earliest = {}
    for frame in (previous, batch):
        if frame is None or not {"match_id", "scheduled_at"}.issubset(frame.columns):
            continue
        for match_id, start in zip(frame.match_id, frame.scheduled_at):
            match_id = _match_id(match_id)
            start = pd.to_datetime(start, utc=True, errors="coerce")
            if match_id is not None and pd.notna(start):
                earliest[match_id] = min(earliest.get(match_id, start), start)
    records = []
    for row in rows.to_dict("records"):
        match_id = _match_id(row.get("match_id"))
        start = pd.to_datetime(row.get("scheduled_at"), utc=True, errors="coerce")
        names = (row.get("team_a_name"), row.get("team_b_name"))
        keys = (row.get("team_a_key"), row.get("team_b_key"))
        eligible = (match_id is not None and pd.notna(start) and match_id in earliest
                    and predicted_at < start and predicted_at < earliest[match_id]
                    and _match_id(row.get("tier")) == 3 and _match_id(row.get("best_of")) == 3
                    and all(_identity(value) for value in (*names, *keys))
                    and names[0].strip().casefold() != names[1].strip().casefold()
                    and keys[0].strip().casefold() != keys[1].strip().casefold())
        records.append((score_fields(row.get("p_team_a_win")) if eligible else None) or {})
    result = rows.copy()
    fields = pd.DataFrame(records)
    for column in fields:
        result[column] = fields[column].to_numpy()
    return result
