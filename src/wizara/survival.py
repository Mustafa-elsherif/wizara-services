"""Waiting times when some waits have not ended yet.

Kaplan-Meier (1958) estimates the chance a request is still open after t days, using
every request for as long as it was watched. Harrell's concordance and the
inverse-probability-of-censoring weighted Brier score (Graf et al., 1999) judge a model's
forecasts on the same footing.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Curve:
    times: np.ndarray  # distinct times at which a request ended
    still_open: np.ndarray  # chance of still being open just after each time
    at_risk: np.ndarray
    ended: np.ndarray

    def at(self, t) -> np.ndarray:
        """Chance of still being open after t days (a step function, 1 before any end)."""
        if not len(self.times):  # nothing ever ended: everything is still open
            return np.ones_like(np.asarray(t, float))
        i = np.searchsorted(self.times, np.asarray(t, float), side="right") - 1
        return np.where(i >= 0, self.still_open[np.maximum(i, 0)], 1.0)

    def median(self) -> float:
        """The first time the curve falls to one half or below; infinite if it never does."""
        below = np.flatnonzero(self.still_open <= 0.5)
        return float(self.times[below[0]]) if len(below) else float("inf")

    def band(self, t, z: float = 1.96) -> tuple[np.ndarray, np.ndarray]:
        """A 95% interval for the curve at t: Greenwood's variance on the log-minus-log
        scale, which keeps the interval between 0 and 1."""
        t = np.asarray(t, float)
        with np.errstate(divide="ignore", invalid="ignore"):
            steps = self.ended / (self.at_risk * (self.at_risk - self.ended))
        greenwood = np.cumsum(np.where(np.isfinite(steps), steps, 0.0))
        i = np.searchsorted(self.times, t, side="right") - 1
        s = self.at(t)
        var = np.where(i >= 0, greenwood[np.maximum(i, 0)] if len(self.times) else 0.0, 0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            log_s = np.log(s)
            spread = z * np.sqrt(var) / np.abs(log_s)
            low = np.exp(-np.exp(np.log(-log_s) + spread))
            high = np.exp(-np.exp(np.log(-log_s) - spread))
        whole = (s >= 1) | (s <= 0) | ~np.isfinite(spread)
        return np.where(whole, s, low), np.where(whole, s, high)

    def quantile(self, q: float) -> float:
        below = np.flatnonzero(self.still_open <= 1 - q)
        return float(self.times[below[0]]) if len(below) else float("inf")


def kaplan_meier(days: np.ndarray, ended: np.ndarray) -> Curve:
    days = np.asarray(days, float)
    ended = np.asarray(ended, bool)
    times = np.unique(days[ended])
    order = np.sort(days)
    at_risk = len(days) - np.searchsorted(order, times, side="left")
    counts = np.searchsorted(np.sort(days[ended]), times, side="right") - np.searchsorted(
        np.sort(days[ended]), times, side="left"
    )
    still_open = np.cumprod(1 - counts / at_risk)
    return Curve(times, still_open, at_risk, counts)


def naive_median(days: np.ndarray, ended: np.ndarray) -> float:
    """What a report that ignores open requests would say."""
    closed = np.asarray(days, float)[np.asarray(ended, bool)]
    return float(np.median(closed)) if len(closed) else float("nan")


def concordance(days: np.ndarray, ended: np.ndarray, risk: np.ndarray) -> float:
    """Harrell's C: of pairs where the shorter wait ended, how often the model expected it
    to end sooner (gave it a higher chance of closing). Ties in risk count one half.

    Requests are taken from the longest wait down, and a Fenwick tree over risk ranks
    counts, for each ended request, the later ones with lower or equal risk: O(n log n).
    """
    days = np.asarray(days, float)
    ended = np.asarray(ended, bool)
    _, rank = np.unique(np.asarray(risk, float), return_inverse=True)
    size = rank.max() + 2
    tree = np.zeros(size, dtype=np.int64)

    def add(i: int) -> None:
        i += 1
        while i < size:
            tree[i] += 1
            i += i & -i

    def below(i: int) -> int:  # how many inserted have rank < i
        total = 0
        while i > 0:
            total += tree[i]
            i -= i & -i
        return int(total)

    order = np.argsort(-days, kind="stable")
    good = total = 0.0
    inserted = 0
    k = 0
    while k < len(order):
        j = k
        while j < len(order) and days[order[j]] == days[order[k]]:
            j += 1
        group = order[k:j]
        for i in group[ended[group]]:
            lower, upto = below(rank[i]), below(rank[i] + 1)
            good += lower + 0.5 * (upto - lower)
            total += inserted
        for i in group:
            add(rank[i])
        inserted += len(group)
        k = j
    return float(good / total) if total else float("nan")


def brier(
    days: np.ndarray, ended: np.ndarray, still_open: np.ndarray, t: float, censoring: Curve
) -> float:
    """IPCW Brier score at t for forecasts of the chance of still being open after t."""
    days = np.asarray(days, float)
    ended = np.asarray(ended, bool)
    p = np.asarray(still_open, float)
    g_before = np.clip(censoring.at(days - 1e-9), 1e-6, None)
    g_t = max(float(censoring.at(t)), 1e-6)
    closed_by_t = (days <= t) & ended
    open_at_t = days > t
    score = np.where(closed_by_t, p**2 / g_before, 0.0) + np.where(
        open_at_t, (1 - p) ** 2 / g_t, 0.0
    )
    return float(score.mean())


def censoring_curve(days: np.ndarray, ended: np.ndarray) -> Curve:
    """Kaplan-Meier of the censoring times: the chance a request was still being watched."""
    return kaplan_meier(days, ~np.asarray(ended, bool))


def logrank(days: np.ndarray, ended: np.ndarray, groups: np.ndarray) -> dict:
    """The k-sample log-rank test (Mantel, 1966): do the groups' waiting curves differ by
    more than chance would explain? Returns the chi-square statistic, its degrees of
    freedom and the p-value."""
    from scipy.stats import chi2

    days = np.asarray(days, float)
    ended = np.asarray(ended, bool)
    labels, g = np.unique(np.asarray(groups), return_inverse=True)
    k = len(labels)
    times = np.unique(days[ended])
    observed = np.zeros(k)
    expected = np.zeros(k)
    cov = np.zeros((k, k))
    for t in times:
        risk_mask = days >= t
        n_g = np.bincount(g[risk_mask], minlength=k).astype(float)
        d_g = np.bincount(g[ended & (days == t)], minlength=k).astype(float)
        n, d = n_g.sum(), d_g.sum()
        observed += d_g
        expected += d * n_g / n
        if n > 1:
            share = n_g / n
            cov += d * (n - d) / (n - 1) * (np.diag(share) - np.outer(share, share))
    diff = (observed - expected)[:-1]
    stat = float(diff @ np.linalg.pinv(cov[:-1, :-1]) @ diff)
    return {"chi2": round(stat, 3), "df": k - 1, "p": float(chi2.sf(stat, k - 1))}
