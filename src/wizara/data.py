"""The pinned source file, checked before any use.

111,069 service requests made to New York City's 311 line from 4 to 31 October 2013, as
published by NYC Open Data, in the copy kept by the pandas-cookbook repository on GitHub
at a fixed commit. The file was taken in the early hours of 31 October, so many requests
were still open: their waiting time is only known to be longer than what had passed.
"""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

import duckdb

NAME = "311-service-requests.csv"
SOURCE = (
    "https://raw.githubusercontent.com/jvns/pandas-cookbook/"
    "69d3389e4d9fee6dcf8e59e4c91397e81da79163/cookbook/data/" + NAME
)
SHA256 = "910a32c684435a8cc4d75e55abe2c6b8a1ba4af0724b06d3ca4dc9c76ce8a1a3"
ROWS = 111_069
LIMIT = 64_000_000
STAMP = "%m/%d/%Y %I:%M:%S %p"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def fetch(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / NAME
    if path.exists() and digest(path.read_bytes()) == SHA256:
        return folder
    with urllib.request.urlopen(SOURCE, timeout=120) as reply:  # noqa: S310 - fixed https URL
        raw = reply.read(LIMIT + 1)
    if len(raw) > LIMIT or digest(raw) != SHA256:
        raise ValueError("the download does not match the pinned hash")
    partial = path.with_suffix(".part")
    partial.write_bytes(raw)
    partial.replace(path)
    return folder


def connect(folder: Path) -> duckdb.DuckDBPyConnection:
    """An in-memory database with a `raw` table of the file, and no access to anything else."""
    path = folder / NAME
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing; run `wizara fetch` first")
    if digest(path.read_bytes()) != SHA256:
        raise ValueError(f"{path} does not match the pinned hash")
    db = duckdb.connect()
    db.execute("SET threads = 1")  # the same order every time, so the same results
    db.execute(
        f"""
        CREATE TABLE raw AS SELECT
            "Unique Key"::BIGINT AS id,
            strptime("Created Date", '{STAMP}') AS created,
            try_strptime("Closed Date", '{STAMP}') AS closed,
            try_strptime("Due Date", '{STAMP}') AS due,
            "Agency" AS agency, "Complaint Type" AS kind, "Descriptor" AS detail,
            "Location Type" AS place, "Borough" AS borough, "Status" AS status
        FROM read_csv(?, all_varchar = true, header = true)""",  # noqa: S608 - STAMP is a constant
        [str(path)],
    )
    db.execute("SET enable_external_access = false")
    db.execute("SET lock_configuration = true")
    if db.execute("SELECT count(*) FROM raw").fetchone()[0] != ROWS:
        raise ValueError("the file does not hold every request")
    return db
