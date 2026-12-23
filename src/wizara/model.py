"""Forecast each request's chance of still being open after t days.

A discrete-time hazard model: the first two weeks are cut into eleven intervals, finer at
the start where most closings happen. Every request gives one row per interval it was
watched through, marked 1 in the interval it closed. Gradient-boosted trees learn the
chance of closing in an interval given that it is still open, and the chances multiply
into a survival curve. The baselines are Kaplan-Meier curves for everyone, for the
request's agency, and for its complaint type.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from . import survival as sv
from .features import CATEGORIES, Requests

BREAKS = np.array([0, 1 / 24, 4 / 24, 1, 2, 3, 4, 5, 6, 7, 10, 14], float)


def expand(x: np.ndarray, days: np.ndarray, ended: np.ndarray):
    """Person-period rows. A wait that was still open part-way through an interval gives no
    row for that interval: it was not watched to the end of it."""
    rows, target = [], []
    for i in range(len(days)):
        for k in range(len(BREAKS) - 1):
            if ended[i] and days[i] <= BREAKS[k + 1]:
                rows.append((i, k))
                target.append(1)
                break
            if days[i] < BREAKS[k + 1]:
                break  # watched only part of this interval
            rows.append((i, k))
            target.append(0)
    idx = np.array(rows)
    return np.column_stack([x[idx[:, 0]], idx[:, 1]]), np.array(target)


class Hazard:
    def __init__(self, seed: int = 0):
        self.trees = HistGradientBoostingClassifier(
            max_iter=300,
            learning_rate=0.08,
            max_leaf_nodes=63,
            min_samples_leaf=50,
            l2_regularization=1.0,
            categorical_features=list(range(len(CATEGORIES))),
            random_state=seed,
        )

    def fit(self, x: np.ndarray, days: np.ndarray, ended: np.ndarray) -> Hazard:
        xs, y = expand(x, days, ended)
        self.trees.fit(xs, y)
        return self

    def curves(self, x: np.ndarray) -> np.ndarray:
        """Chance of still being open at each break after the first: (requests, 11)."""
        k = len(BREAKS) - 1
        xs = np.column_stack([np.repeat(x, k, axis=0), np.tile(np.arange(k), len(x))])
        h = self.trees.predict_proba(xs)[:, 1].reshape(len(x), k)
        return np.cumprod(1 - h, axis=1)


def at(curves: np.ndarray, t: float) -> np.ndarray:
    """Chance of still being open after t days, from curves on BREAKS[1:]."""
    j = np.searchsorted(BREAKS[1:], t, side="right") - 1
    return np.ones(len(curves)) if j < 0 else curves[:, j]


class GroupKM:
    """Kaplan-Meier per group (complaint type or agency), with the overall curve for
    groups with fewer than `least` training requests."""

    def __init__(self, train: Requests, by: str, least: int = 30):
        self.by = by
        self.overall = sv.kaplan_meier(train.days, train.ended)
        self.curves = {}
        for g in np.unique(train.text[by]):
            m = train.text[by] == g
            if m.sum() >= least:
                self.curves[g] = sv.kaplan_meier(train.days[m], train.ended[m])

    def curves_for(self, r: Requests) -> np.ndarray:
        out = np.empty((len(r.id), len(BREAKS) - 1))
        for g in np.unique(r.text[self.by]):
            m = r.text[self.by] == g
            out[m] = self.curves.get(g, self.overall).at(BREAKS[1:])
        return out
