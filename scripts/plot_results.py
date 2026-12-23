"""Two charts for the README: naive against honest waits by agency, and boroughs before
and after putting them on the same mix of complaints."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
INK, SOFT, GRID, BLUE, ORANGE = "#1f1f1f", "#6b6b6b", "#e6e6e6", "#257de0", "#f47230"


def main() -> None:
    r = json.loads((ROOT / "docs" / "results.json").read_text(encoding="utf-8"))
    agencies = [a for a in r["agencies"] if a["requests"] >= 1000]
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 5.2), dpi=150)
    for ax in (left, right):
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(GRID)
        ax.tick_params(colors=SOFT, labelsize=9)
        ax.set_axisbelow(True)
        ax.xaxis.grid(True, color=GRID)
    agencies = agencies[::-1]
    y = list(range(len(agencies)))
    edge = 40.0
    for v, a in zip(y, agencies, strict=True):
        honest = a["median_days"] if a["median_days"] is not None else edge
        left.plot([a["naive_median_days"], honest], [v, v], color=GRID, lw=2, zorder=1)
    left.scatter(
        [a["naive_median_days"] for a in agencies],
        y,
        s=36,
        color=ORANGE,
        zorder=2,
        label="median of closed requests only",
    )
    known = [
        (v, a["median_days"])
        for v, a in zip(y, agencies, strict=True)
        if a["median_days"] is not None
    ]
    left.scatter(
        [m for _, m in known],
        [v for v, _ in known],
        s=36,
        color=BLUE,
        zorder=2,
        label="median counting open requests",
    )
    unknown = [v for v, a in zip(y, agencies, strict=True) if a["median_days"] is None]
    left.scatter(
        [edge] * len(unknown),
        unknown,
        s=44,
        marker=">",
        color=BLUE,
        zorder=2,
        label="over half still open when the file ends",
    )
    left.set_xscale("log")
    left.set_xlim(0.05, 60)
    left.minorticks_off()
    left.set_xticks([1 / 12, 1, 7, 30], ["2 hours", "1 day", "1 week", "1 month"])
    left.set_yticks(y, [a["name"] for a in agencies])
    left.set_title(
        "How long a request waits, by agency, October 2013", loc="left", color=INK, fontsize=10
    )
    left.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.1), ncol=1)
    b = r["boroughs"]["boroughs"]
    names = list(b)[::-1]
    y = range(len(names))
    right.barh(
        [v + 0.2 for v in y],
        [b[n]["open_after_crude"] for n in names],
        height=0.4,
        color=ORANGE,
        label="as they are",
    )
    right.barh(
        [v - 0.2 for v in y],
        [b[n]["open_after_same_mix"] for n in names],
        height=0.4,
        color=BLUE,
        label="on the city's mix of complaints",
    )
    right.set_yticks(list(y), [n.title() for n in names])
    right.set_xlim(0, 0.8)
    right.set_xticks([0, 0.2, 0.4, 0.6, 0.8], ["0", "20%", "40%", "60%", "80%"])
    right.set_title("Still open after 3 days, by borough", loc="left", color=INK, fontsize=10)
    right.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0, -0.1), ncol=1)
    fig.tight_layout()
    fig.savefig(ROOT / "docs" / "results.png")


if __name__ == "__main__":
    main()
