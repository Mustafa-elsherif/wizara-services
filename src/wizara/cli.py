"""wizara fetch | check | agencies | wait COMPLAINT [--borough B] | boroughs COMPLAINT."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from . import clean, data
from . import survival as sv

HORIZONS = (1, 3, 7)


def ready(folder: Path):
    db = data.connect(folder)
    return db, clean.build(db)


def summary(rows: list[tuple]) -> dict:
    days = np.array([r[0] for r in rows], float)
    ended = np.array([r[1] for r in rows], bool)
    km = sv.kaplan_meier(days, ended)
    median = km.median()
    return {
        "requests": len(rows),
        "closed": round(float(ended.mean()), 3),
        "typical_days_closed_only": round(sv.naive_median(days, ended), 2),
        "typical_days_counting_open": None if np.isinf(median) else round(median, 2),
        "still_open_after": {
            (f"{t} day" if t == 1 else f"{t} days"): round(float(km.at(t)), 3) for t in HORIZONS
        },
    }


def boroughs(db, complaint: str, out) -> int:
    """Each borough's waits for one complaint, and whether they differ by more than chance
    (the log-rank test). Requests with no borough are left out."""
    rows = db.execute(
        """SELECT borough, days, ended FROM requests
           WHERE flag <> 'closed before opened' AND upper(kind) = upper(?)
             AND borough <> 'Unspecified'""",
        [complaint],
    ).fetchall()
    if not rows:
        print(f"wizara: no requests match {complaint!r}", file=sys.stderr)
        return 1
    where = np.array([r[0] for r in rows], dtype=object)
    days = np.array([r[1] for r in rows], float)
    ended = np.array([r[2] for r in rows], bool)
    by = {}
    for b in sorted(set(where)):
        m = where == b
        by[b] = summary([(d, e) for d, e in zip(days[m], ended[m], strict=True)])
    test = sv.logrank(days, ended, where) if len(by) > 1 else None
    print(
        json.dumps({"complaint": complaint, "boroughs": by, "log_rank": test}, indent=2), file=out
    )
    return 0


def main(argv: list[str] | None = None, out=sys.stdout) -> int:
    parser = argparse.ArgumentParser(prog="wizara", description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"), help="folder of the file")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("fetch", help="download and check the pinned file")
    commands.add_parser("check", help="what cleaning found")
    commands.add_parser("agencies", help="every agency's waits, measured both ways")
    wait = commands.add_parser("wait", help="the waits for one kind of complaint")
    wait.add_argument("complaint", help='as in the data, such as "HEATING"')
    wait.add_argument("--borough", help='such as "QUEENS"')
    across = commands.add_parser("boroughs", help="one complaint's waits in every borough")
    across.add_argument("complaint", help='as in the data, such as "Noise"')
    args = parser.parse_args(argv)
    try:
        if args.action == "fetch":
            print(data.fetch(args.data), file=out)
            return 0
        db, report = ready(args.data)
        if args.action == "check":
            print(json.dumps(report, indent=2), file=out)
            return 0
        if args.action == "agencies":
            busy = """SELECT agency FROM requests GROUP BY 1
                      HAVING count(*) >= 100 ORDER BY count(*) DESC"""
            names = [a for (a,) in db.execute(busy).fetchall()]
            print(
                f"{'agency':<8} {'requests':>8} {'closed only':>12} {'counting open':>14} "
                f"{'open after 7 d':>15}",
                file=out,
            )
            for a in names:
                s = summary(clean.timed(db, "agency = ?", [a]))
                honest = s["typical_days_counting_open"]
                print(
                    f"{a:<8} {s['requests']:>8,} {s['typical_days_closed_only']:>10.2f} d "
                    f"{'not reached' if honest is None else f'{honest:.2f} d':>14} "
                    f"{s['still_open_after']['7 days']:>15.0%}",
                    file=out,
                )
            return 0
        if args.action == "boroughs":
            return boroughs(db, args.complaint, out)
        where, params = "upper(kind) = upper(?)", [args.complaint]
        if args.borough:
            where += " AND upper(borough) = upper(?)"
            params.append(args.borough)
        rows = clean.timed(db, where, params)
        if not rows:
            print(
                f"wizara: no requests match {args.complaint!r}"
                + (f" in {args.borough!r}" if args.borough else ""),
                file=sys.stderr,
            )
            return 1
        print(
            json.dumps(
                {"complaint": args.complaint, "borough": args.borough, **summary(rows)}, indent=2
            ),
            file=out,
        )
        return 0
    except (FileNotFoundError, ValueError) as error:
        print(f"wizara: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
