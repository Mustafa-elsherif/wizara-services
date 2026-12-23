"""What is known about a request the moment it is made.

Categories (agency, complaint type, detail, borough, kind of place) become small integer
codes learned from the training requests; anything rarer than the cut-off, or unseen,
shares one "other" code. Time of day is unknown for requests stamped at midnight.
"""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np

CATEGORIES = {"agency": 20, "kind": 80, "detail": 200, "borough": 6, "place": 40}
NAMES = (*CATEGORIES, "weekday", "hour", "date_only", "due_days", "same_kind_last_day")

QUERY = """
SELECT id, created, agency, kind, detail, borough, place, isodow(created) - 1,
       CASE WHEN date_only THEN NULL ELSE hour(created) + minute(created) / 60 END,
       date_only, due_days,
       count(*) OVER (PARTITION BY kind ORDER BY created
                      RANGE BETWEEN INTERVAL 1 DAY PRECEDING AND CURRENT ROW) - 1,
       days, ended
FROM requests
WHERE flag <> 'closed before opened'
ORDER BY created, id
"""


@dataclass
class Requests:
    id: np.ndarray
    created: np.ndarray  # datetime64[s]
    text: dict[str, np.ndarray]  # the raw category values
    x_numbers: np.ndarray  # weekday, hour, date_only, due_days, same_kind_last_day
    days: np.ndarray  # wait until closing, or until the file was taken
    ended: np.ndarray

    def where(self, mask: np.ndarray) -> Requests:
        return Requests(
            self.id[mask],
            self.created[mask],
            {k: v[mask] for k, v in self.text.items()},
            self.x_numbers[mask],
            self.days[mask],
            self.ended[mask],
        )

    def watched_until(self, moment: np.datetime64) -> Requests:
        """The same requests as they looked at an earlier moment: later closings are
        unknown, so those waits become open ones."""
        seen = (moment - self.created).astype("timedelta64[s]").astype(float) / 86400
        ended = self.ended & (self.days <= seen)
        days = np.where(ended, self.days, np.minimum(self.days, seen))
        out = self.where(np.ones(len(self.id), bool))
        out.days, out.ended = days, ended
        return out


def load(db: duckdb.DuckDBPyConnection) -> Requests:
    rows = db.execute(QUERY).fetchall()
    cols = list(zip(*rows, strict=True))
    text = {
        name: np.array([v or "" for v in cols[2 + i]], dtype=object)
        for i, name in enumerate(CATEGORIES)
    }
    numbers = np.column_stack(
        [np.array([np.nan if v is None else float(v) for v in c]) for c in cols[7:12]]
    )
    return Requests(
        np.array(cols[0]),
        np.array(cols[1], dtype="datetime64[s]"),
        text,
        numbers,
        np.array(cols[12], float),
        np.array(cols[13], bool),
    )


class Codes:
    """Category codes learned from training requests only."""

    def __init__(self, train: Requests):
        self.maps = {}
        for name, keep in CATEGORIES.items():
            values, counts = np.unique(train.text[name], return_counts=True)
            common = values[np.argsort(-counts, kind="stable")][:keep]
            self.maps[name] = {v: i for i, v in enumerate(sorted(common))}

    def other(self, name: str) -> int:
        return len(self.maps[name])

    def matrix(self, r: Requests) -> np.ndarray:
        cats = [
            np.array([self.maps[n].get(v, self.other(n)) for v in r.text[n]], float)
            for n in CATEGORIES
        ]
        return np.column_stack([*cats, r.x_numbers])
