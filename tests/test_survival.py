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


def test_greenwood_band_by_hand():
    days = np.array([1, 2, 2, 3, 4, 5.0])
    ended = np.array([1, 1, 0, 1, 0, 1], bool)
    c = sv.kaplan_meier(days, ended)
    low, high = c.band(np.array([2.5]))
    s = 4 / 6
    var = 1 / (6 * 5) + 1 / (5 * 4)  # Greenwood's sum up to t = 2
    spread = 1.96 * np.sqrt(var) / abs(np.log(s))
    assert np.isclose(low[0], np.exp(-np.exp(np.log(-np.log(s)) + spread)))
    assert np.isclose(high[0], np.exp(-np.exp(np.log(-np.log(s)) - spread)))
    assert low[0] < s < high[0] and c.band(np.array([0.5]))[0][0] == 1.0


def test_band_narrows_with_more_requests():
    rng = np.random.default_rng(2)
    small = sv.kaplan_meier(rng.exponential(3, 100), np.ones(100, bool))
    large = sv.kaplan_meier(rng.exponential(3, 10_000), np.ones(10_000, bool))
    width = [np.subtract(*c.band(np.array([3.0]))[::-1])[0] for c in (small, large)]
    assert width[1] < width[0] / 5


def test_logrank_matches_scipy_for_two_groups():
    from scipy import stats

    rng = np.random.default_rng(5)
    a, b = np.round(rng.exponential(1, 300), 1), np.round(rng.exponential(1.3, 300), 1)
    ea, eb = rng.random(300) < 0.8, rng.random(300) < 0.7
    ref = stats.logrank(
        stats.CensoredData.right_censored(a, ~ea), stats.CensoredData.right_censored(b, ~eb)
    )
    out = sv.logrank(np.r_[a, b], np.r_[ea, eb], np.r_[np.zeros(300), np.ones(300)])
    assert out["chi2"] == pytest.approx(ref.statistic**2, rel=1e-3)
    assert out["p"] == pytest.approx(ref.pvalue, rel=1e-3) and out["df"] == 1


def test_logrank_sees_a_slower_group_among_five():
    rng = np.random.default_rng(6)
    groups = np.repeat(np.arange(5), 400)
    days = rng.exponential(np.where(groups == 4, 2.0, 1.0))
    assert sv.logrank(days, np.ones(2000, bool), groups)["p"] < 1e-6
