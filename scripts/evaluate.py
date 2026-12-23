"""Train on requests made 4 to 16 October, as the record stood on the 17th; test on
requests made 17 to 23 October, watched until the file was taken on the 31st.

Writes docs/results.json and the test forecasts the page export reads.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

from wizara import clean, data, equity
from wizara import features as f
from wizara import model as M
from wizara import survival as sv

ROOT = Path(__file__).resolve().parent.parent
SPLIT = np.datetime64("2013-10-17T00:00:00")
END = np.datetime64("2013-10-24T00:00:00")  # every test request was watched for 7 days
HORIZONS = (1, 3, 7)


def describe(r: f.Requests, by: str, top: int) -> list[dict]:
    """Naive and honest waits per group, over the whole month."""
    groups, counts = np.unique(r.text[by], return_counts=True)
    out = []
    for g in groups[np.argsort(-counts, kind="stable")][:top]:
        m = r.text[by] == g
        km = sv.kaplan_meier(r.days[m], r.ended[m])
        out.append(
            {
                "name": str(g),
                "requests": int(m.sum()),
                "closed": round(float(r.ended[m].mean()), 4),
                "naive_median_days": round(sv.naive_median(r.days[m], r.ended[m]), 3),
                "median_days": None if np.isinf(km.median()) else round(km.median(), 3),
                "open_after": {str(t): round(float(km.at(t)), 4) for t in HORIZONS},
            }
        )
    return out


def boot_c(days, ended, risk, rounds=100, seed=4):
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(rounds):
        i = rng.integers(0, len(days), len(days))
        draws.append(sv.concordance(days[i], ended[i], risk[i]))
    return [round(float(v), 4) for v in np.percentile(draws, [2.5, 97.5])]


def main() -> dict:
    db = data.connect(data.fetch(ROOT / "data"))
    cleaning = clean.build(db)
    cleaning["housing_closed_by_week"] = clean.closed_by_week(db, "HPD")
    r = f.load(db)
    whole = sv.kaplan_meier(r.days, r.ended)
    train = r.where(r.created < SPLIT).watched_until(SPLIT)
    test = r.where((r.created >= SPLIT) & (r.created < END))
    codes = f.Codes(train)
    xt, xs = codes.matrix(train), codes.matrix(test)
    hazard = M.Hazard().fit(xt, train.days, train.ended)
    forecasts = {
        "Hazard trees": hazard.curves(xs),
        "Kaplan-Meier by complaint type": M.GroupKM(train, "kind").curves_for(test),
        "Kaplan-Meier by agency": M.GroupKM(train, "agency").curves_for(test),
        "Kaplan-Meier for everyone": np.tile(
            sv.kaplan_meier(train.days, train.ended).at(M.BREAKS[1:]), (len(test.id), 1)
        ),
    }
    g = sv.censoring_curve(test.days, test.ended)
    km_test = sv.kaplan_meier(test.days, test.ended)
    scores = {}
    for name, curves in forecasts.items():
        risk = 1 - M.at(curves, 3)
        scores[name] = {
            "concordance_at_3_days": round(sv.concordance(test.days, test.ended, risk), 4),
            "concordance_ci95": boot_c(test.days, test.ended, risk),
            "brier": {
                str(t): round(sv.brier(test.days, test.ended, M.at(curves, t), t, g), 4)
                for t in HORIZONS
            },
            "mean_open_forecast": {
                str(t): round(float(M.at(curves, t).mean()), 4) for t in HORIZONS
            },
        }
    p3 = M.at(forecasts["Hazard trees"], 3)
    deciles = []
    for part in np.array_split(np.argsort(p3), 10):
        km = sv.kaplan_meier(test.days[part], test.ended[part])
        deciles.append(
            {"forecast": round(float(p3[part].mean()), 4), "observed": round(float(km.at(3)), 4)}
        )
    due = ~np.isnan(r.x_numbers[:, 3])
    taken = np.datetime64(cleaning["file_taken"])
    age = (taken - r.created).astype("timedelta64[s]").astype(float) / 86400
    passed = due & (r.x_numbers[:, 3] <= age)  # the due date had come by the time it was taken
    on_time = r.ended & (r.days <= r.x_numbers[:, 3])
    by_agency_due = {}
    for ag in np.unique(r.text["agency"][passed]):
        m = passed & (r.text["agency"] == ag)
        if m.sum() >= 100:
            by_agency_due[str(ag)] = {
                "requests": int(m.sum()),
                "closed_by_due_date": round(float(on_time[m].mean()), 4),
            }
    report = {
        "cleaning": cleaning,
        "overall": {
            "requests": int(len(r.id)),
            "naive_median_days": round(sv.naive_median(r.days, r.ended), 3),
            "median_days": round(whole.median(), 3),
            "open_after": {str(t): round(float(whole.at(t)), 4) for t in HORIZONS},
        },
        "agencies": describe(r, "agency", 14),
        "complaint_types": describe(r, "kind", 30),
        "boroughs": equity.standardized(r),
        "due_dates": {
            "requests_with_a_passed_due_date": int(passed.sum()),
            "closed_by_due_date": round(float(on_time[passed].mean()), 4),
            "by_agency": by_agency_due,
        },
        "split": {
            "train": int(len(train.id)),
            "train_closed_by_split": int(train.ended.sum()),
            "test": int(len(test.id)),
            "test_closed": int(test.ended.sum()),
        },
        "test": {
            "forecasters": scores,
            "observed_open_after": {str(t): round(float(km_test.at(t)), 4) for t in HORIZONS},
            "calibration_at_3_days": deciles,
        },
    }
    (ROOT / "docs" / "results.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    np.savez_compressed(
        ROOT / "data" / "test_forecasts.npz", id=test.id, curves=forecasts["Hazard trees"]
    )
    return report


if __name__ == "__main__":
    started = time.time()
    out = main()
    print(json.dumps(out["overall"]), json.dumps(out["test"]["observed_open_after"]))
    for name, s in out["test"]["forecasters"].items():
        print(
            name,
            s["concordance_at_3_days"],
            s["concordance_ci95"],
            s["brier"],
            s["mean_open_forecast"],
        )
    print(f"{time.time() - started:.0f} s", file=sys.stderr)
