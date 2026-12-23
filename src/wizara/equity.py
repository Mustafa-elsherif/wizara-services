"""Do some boroughs wait longer for the same service?

Raw comparisons mislead: a borough with more heating complaints will look slow because
heating is slow everywhere. Direct standardization asks how each borough would fare if it
had the city's mix of complaints: for every complaint type common in all five boroughs,
the borough's own Kaplan-Meier chance of still being open after t days, weighted by the
type's share of the city's requests.
"""

from __future__ import annotations

import numpy as np

from . import survival as sv
from .features import Requests

BOROUGHS = ("BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND")


def standardized(r: Requests, t: float = 3.0, least: int = 30) -> dict:
    kinds = [
        k
        for k in np.unique(r.text["kind"])
        if all(((r.text["kind"] == k) & (r.text["borough"] == b)).sum() >= least for b in BOROUGHS)
    ]
    in_city = np.isin(r.text["borough"], BOROUGHS)
    covered = in_city & np.isin(r.text["kind"], kinds)
    weights = np.array([((r.text["kind"] == k) & in_city).sum() for k in kinds], float)
    weights /= weights.sum()
    out = {
        "days": t,
        "complaint_types": len(kinds),
        "share_of_requests_covered": round(float(covered.sum() / in_city.sum()), 4),
        "boroughs": {},
    }
    differ = []
    for k in kinds:
        m = covered & (r.text["kind"] == k)
        test = sv.logrank(r.days[m], r.ended[m], r.text["borough"][m])
        differ.append(
            {"complaint": str(k), "requests": int(m.sum()), "chi2": test["chi2"], "p": test["p"]}
        )
    out["log_rank_by_complaint"] = sorted(differ, key=lambda d: -d["chi2"])
    out["complaints_where_boroughs_differ"] = int(sum(d["p"] < 0.01 for d in differ))
    for b in BOROUGHS:
        here = r.text["borough"] == b
        crude = sv.kaplan_meier(r.days[here], r.ended[here]).at(t)
        same_mix = sum(
            w
            * sv.kaplan_meier(
                r.days[here & (r.text["kind"] == k)], r.ended[here & (r.text["kind"] == k)]
            ).at(t)
            for w, k in zip(weights, kinds, strict=True)
        )
        out["boroughs"][b] = {
            "requests": int(here.sum()),
            "open_after_crude": round(float(crude), 4),
            "open_after_same_mix": round(float(same_mix), 4),
        }
    return out
