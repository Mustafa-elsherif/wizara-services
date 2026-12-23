import numpy as np

from wizara import model as M
from wizara.features import NAMES, Requests


def test_expand_gives_one_row_per_interval_watched():
    x = np.zeros((3, 2))
    days = np.array([0.0, 2.5, 2.5])
    ended = np.array([True, True, False])
    rows, y = M.expand(x, days, ended)
    periods = rows[:, -1].astype(int)
    # Closed instantly: one row, closed in the first interval.
    assert list(periods[:1]) == [0] and y[0] == 1
    # Closed at 2.5 days: intervals up to [2, 3), closing in the last.
    second = periods[1:6]
    assert list(second) == [0, 1, 2, 3, 4] and list(y[1:6]) == [0, 0, 0, 0, 1]
    # Open at 2.5 days: watched through [1, 2) only.
    assert list(periods[6:]) == [0, 1, 2, 3] and not y[6:].any()


def fake(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    kind = rng.integers(0, 2, n)  # kind 1 closes ten times faster
    true = rng.exponential(np.where(kind == 1, 0.3, 3.0))
    watched = rng.uniform(0, 14, n)
    text = {k: np.array(["a"] * n, dtype=object) for k in ("agency", "detail", "borough", "place")}
    text["kind"] = np.where(kind == 1, "fast", "slow").astype(object)
    numbers = np.zeros((n, len(NAMES) - 5))
    created = np.datetime64("2013-10-04") + np.arange(n).astype("timedelta64[m]")
    return Requests(
        np.arange(n), created, text, numbers, np.minimum(true, watched), true <= watched
    ), kind


def test_hazard_model_learns_that_one_kind_is_faster():
    r, kind = fake()
    x = np.column_stack([np.zeros(len(kind)), kind, np.zeros((len(kind), 3)), r.x_numbers])
    curves = M.Hazard().fit(x, r.days, r.ended).curves(x)
    open_after_a_day = M.at(curves, 1)
    assert open_after_a_day[kind == 1].mean() < 0.15 < 0.6 < open_after_a_day[kind == 0].mean()
    assert (np.diff(curves, axis=1) <= 1e-12).all()


def test_group_km_falls_back_to_everyone_for_rare_groups():
    r, _ = fake()
    r.text["kind"][:10] = "rare"
    km = M.GroupKM(r, "kind")
    assert "rare" not in km.curves and set(km.curves) == {"fast", "slow"}
    out = km.curves_for(r.where(np.arange(len(r.id)) < 12))
    assert np.allclose(out[0], km.overall.at(M.BREAKS[1:]))
