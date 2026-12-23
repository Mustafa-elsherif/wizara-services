"""The page's data: honest waiting curves by agency and complaint type, forecasts for new
requests by type and borough, the daily flow, and the backtest figures."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from wizara import clean, data
from wizara import features as f
from wizara import model as M
from wizara import survival as sv

ROOT = Path(__file__).resolve().parent.parent
GRID = np.array([0, 1 / 24, 4 / 24, 0.5, 1, 1.5, 2, 3, 4, 5, 6, 7, 10, 14, 21, 27], float)
BOROUGHS = ("BRONX", "BROOKLYN", "MANHATTAN", "QUEENS", "STATEN ISLAND")


def curve(days, ended) -> list[float]:
    return [round(float(v), 4) for v in sv.kaplan_meier(days, ended).at(GRID)]


def band(days, ended) -> list[list[float]]:
    low, high = sv.kaplan_meier(days, ended).band(GRID)
    return [[round(float(a), 4) for a in low], [round(float(b), 4) for b in high]]


def main() -> dict:
    db = data.connect(data.fetch(ROOT / "data"))
    cleaning = clean.build(db)
    cleaning["housing_closed_by_week"] = clean.closed_by_week(db, "HPD")
    results = json.loads((ROOT / "docs" / "results.json").read_text(encoding="utf-8"))
    r = f.load(db)
    groups = {}
    for by, rows in (("agency", results["agencies"]), ("kind", results["complaint_types"])):
        for g in rows:
            m = r.text[by] == g["name"]
            closed = r.days[m][r.ended[m]]
            naive = [round(float((closed > t).mean()), 4) for t in GRID]  # closed ones only
            groups.setdefault(by, []).append(
                {
                    **g,
                    "curve": curve(r.days[m], r.ended[m]),
                    "band": band(r.days[m], r.ended[m]),
                    "closed_only": naive,
                }
            )
    saved = np.load(ROOT / "data" / "test_forecasts.npz")
    index = {int(i): k for k, i in enumerate(r.id)}
    rows = np.array([index[int(i)] for i in saved["id"]])
    kinds, boroughs = r.text["kind"][rows], r.text["borough"][rows]
    estimates = {}
    for g in results["complaint_types"]:
        for b in BOROUGHS:
            m = (kinds == g["name"]) & (boroughs == b)
            if m.sum() < 20:
                continue
            mean = saved["curves"][m].mean(axis=0)
            estimates.setdefault(g["name"], {})[b] = {
                "requests": int(m.sum()),
                "forecast": [1.0] + [round(float(v), 4) for v in mean],
            }
    flow = db.execute("""
        SELECT d, sum(made), sum(done) FROM (
            SELECT CAST(created AS DATE) AS d, 1 AS made, 0 AS done FROM requests
            WHERE flag <> 'closed before opened'
            UNION ALL
            SELECT CAST(created + to_seconds(CAST(days * 86400 AS BIGINT)) AS DATE), 0, 1
            FROM requests WHERE ended AND flag <> 'closed before opened')
        GROUP BY 1 ORDER BY 1""").fetchall()
    page = {
        "file_taken": cleaning["file_taken"],
        "cleaning": cleaning,
        "overall": {**results["overall"], "curve": curve(r.days, r.ended)},
        "grid": [round(float(v), 4) for v in GRID],
        "breaks": [round(float(v), 4) for v in M.BREAKS],
        "agencies": groups["agency"],
        "kinds": groups["kind"],
        "estimates": estimates,
        "flow": [{"day": str(d), "made": int(a), "closed": int(b)} for d, a, b in flow],
        "due_dates": results["due_dates"],
        "boroughs": results["boroughs"],
        "test": results["test"],
        "split": results["split"],
    }
    (ROOT / "docs" / "data.json").write_text(
        json.dumps(page, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    return page


if __name__ == "__main__":
    page = main()
    print(
        len(page["estimates"]),
        sum(len(v) for v in page["estimates"].values()),
        page["flow"][:2],
        page["flow"][-2:],
    )
