import numpy as np

from wizara import equity
from wizara.features import Requests


def city(seed=0):
    """Every borough serves each kind equally fast; the Bronx just gets more slow kinds."""
    rng = np.random.default_rng(seed)
    kinds, boroughs, days = [], [], []
    for b in equity.BOROUGHS:
        slow_share = 0.8 if b == "BRONX" else 0.3
        for _ in range(2000):
            slow = rng.random() < slow_share
            kinds.append("slow" if slow else "fast")
            boroughs.append(b)
            days.append(rng.exponential(6.0 if slow else 0.5))
    n = len(days)
    text = {
        "kind": np.array(kinds, dtype=object),
        "borough": np.array(boroughs, dtype=object),
        "agency": np.array(["X"] * n, dtype=object),
        "detail": np.array([""] * n, dtype=object),
        "place": np.array([""] * n, dtype=object),
    }
    created = np.datetime64("2013-10-04") + np.zeros(n).astype("timedelta64[s]")
    return Requests(np.arange(n), created, text, np.zeros((n, 5)), np.array(days), np.ones(n, bool))


def test_mix_explains_the_crude_gap():
    out = equity.standardized(city())
    b = out["boroughs"]
    assert out["complaint_types"] == 2 and out["share_of_requests_covered"] == 1.0
    assert b["BRONX"]["open_after_crude"] > b["QUEENS"]["open_after_crude"] + 0.15
    same = [v["open_after_same_mix"] for v in b.values()]
    assert max(same) - min(same) < 0.04


def test_log_rank_finds_no_difference_when_service_is_equal():
    out = equity.standardized(city(seed=3))
    assert len(out["log_rank_by_complaint"]) == 2
    assert out["complaints_where_boroughs_differ"] == 0
