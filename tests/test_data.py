import duckdb
import pytest

from wizara import data


def test_a_missing_or_changed_file_is_refused(tmp_path):
    with pytest.raises(FileNotFoundError, match="wizara fetch"):
        data.connect(tmp_path)
    (tmp_path / data.NAME).write_text("Unique Key\n1\n")
    with pytest.raises(ValueError, match="hash"):
        data.connect(tmp_path)


def test_every_request_is_read(db):
    rows, first, last = db.execute(
        "SELECT count(*), min(created), max(created) FROM raw"
    ).fetchone()
    assert rows == data.ROWS
    assert str(first) == "2013-10-04 13:00:00" and str(last) == "2013-10-31 02:08:41"


def test_the_database_reads_nothing_else(db):
    with pytest.raises(duckdb.Error):
        db.execute("SELECT * FROM read_csv('/etc/hostname')")
