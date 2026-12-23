import numpy as np
import pytest

from wizara import survival as sv


def test_kaplan_meier_by_hand():
    # Ends at 1, 2, 3 and 5; one wait was still open at 2 and one at 4.
    days = np.array([1, 2, 2, 3, 4, 5.0])
    ended = np.array([1, 1, 0, 1, 0, 1], bool)
    c = sv.kaplan_meier(days, ended)
    assert list(c.times) == [1, 2, 3, 5]
    assert np.allclose(c.still_open, [5 / 6, 4 / 6, 4 / 9, 0])
    assert c.at(0.5) == 1 and np.isclose(c.at(2.5), 4 / 6) and c.median() == 3


def test_open_waits_make_the_median_longer_than_a_naive_one():
    rng = np.random.default_rng(0)
    true = rng.exponential(5, 20_000)
    watched = rng.uniform(0, 10, 20_000)
    days, ended = np.minimum(true, watched), true <= watched
    assert sv.naive_median(days, ended) < 3
    assert sv.kaplan_meier(days, ended).median() == pytest.approx(5 * np.log(2), rel=0.05)


def brute(days, ended, risk):
    good = total = 0.0
    for i in range(len(days)):
        if not ended[i]:
            continue
        for j in range(len(days)):
            if days[j] > days[i]:
                total += 1
                good += 1.0 if risk[i] > risk[j] else 0.5 if risk[i] == risk[j] else 0.0
    return good / total


def test_concordance_matches_the_definition():
    rng = np.random.default_rng(1)
    days = rng.integers(0, 20, 400).astype(float)
    ended = rng.random(400) < 0.6
    risk = rng.integers(0, 15, 400).astype(float)
    assert sv.concordance(days, ended, risk) == pytest.approx(brute(days, ended, risk))
    assert sv.concordance(days, np.ones(400, bool), -days) == 1.0


def test_brier_is_zero_for_a_perfect_forecast_and_quarter_for_a_coin():
    days = np.array([1.0, 2, 6, 8])
    ended = np.ones(4, bool)
    g = sv.censoring_curve(days, ended)
    perfect = (days > 3).astype(float)
    assert sv.brier(days, ended, perfect, 3, g) == 0
    assert sv.brier(days, ended, np.full(4, 0.5), 3, g) == pytest.approx(0.25)
