"""Check that a fresh evaluation matches the committed one within a small tolerance.

Gradient-boosted trees can differ slightly between library versions and processors, so
numbers that depend on forecasts must agree closely, not bit for bit. Counts of the data
itself must agree exactly.
"""

from __future__ import annotations

import json
import pathlib
import sys

TOLERANCE = 0.01  # relative
EXACT = {"requests", "usable", "closed", "still_open", "date_without_time", "train", "test", "train_closed_by_split", "test_closed", "requests_with_a_passed_due_date"}  # counts of data
    "lines",
    "customers",
    "products",
    "invoices",
    "training_rows",
    "training_cutoffs",
}  # counts of data
ALLOWANCE: dict[str, float] = {}


def walk(a, b, path=""):
    if isinstance(a, dict):
        if set(a) != set(b):
            yield f"{path}: keys differ"
            return
        for k in a:
            yield from walk(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list):
        if len(a) != len(b):
            yield f"{path}: lengths differ"
            return
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            yield from walk(x, y, f"{path}[{i}]")
    elif isinstance(a, bool) or (isinstance(a, int) and path.rsplit(".", 1)[-1] in EXACT):
        if a != b:
            yield f"{path}: {a} != {b}"
    elif isinstance(a, float | int):
        allowed = ALLOWANCE.get(path.rsplit(".", 1)[-1], TOLERANCE * max(abs(a), 1.0))
        if isinstance(a, int):
            allowed = max(allowed, 1.0)  # a small count can move by one student
        if abs(a - b) > allowed:
            yield f"{path}: {a} vs {b}"
    elif a != b:
        yield f"{path}: {a!r} != {b!r}"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: compare_results.py COMMITTED.json FRESH.json")
        return 2
    committed, fresh = (json.loads(pathlib.Path(a).read_text(encoding="utf-8")) for a in argv)
    problems = list(walk(committed, fresh))
    for p in problems:
        print(p)
    print(f"{len(problems)} differences beyond {TOLERANCE}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
