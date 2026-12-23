import duckdb

from wizara import clean


def tiny(rows):
    db = duckdb.connect()
    db.execute("""CREATE TABLE raw (id BIGINT, created TIMESTAMP, closed TIMESTAMP,
                  due TIMESTAMP, agency VARCHAR, kind VARCHAR, detail VARCHAR, place VARCHAR,
                  borough VARCHAR, status VARCHAR)""")
    db.executemany("INSERT INTO raw VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return db


def row(i, created, closed=None, due=None):
    return (i, created, closed, due, "DOT", "Street Light Condition", None, None, "QUEENS", "Open")


def test_waits_flags_and_censoring():
    db = tiny(
        [
            row(1, "2013-10-10 10:00:00", "2013-10-11 22:00:00", "2013-10-12 10:00:00"),
            row(2, "2013-10-20 00:00:00"),  # still open, stamped at midnight
            row(3, "2013-10-12 08:00:00", "2013-10-12 07:00:00"),  # closed before opened
            row(4, "2013-10-15 09:00:00", "2013-10-15 09:00:00"),  # closed instantly
            row(5, "2013-10-30 12:00:00", "2013-10-31 00:00:00"),  # the latest moment in the file
        ]
    )
    report = clean.build(db)
    got = {
        r[0]: r[1:]
        for r in db.execute(
            "SELECT id, ended, round(days, 3), flag, date_only, due_days FROM requests"
        ).fetchall()
    }
    assert got[1][:3] == (True, 1.5, "ok") and got[1][4] == 2.0
    assert got[2][:2] == (False, 11.0) and got[2][3] is True  # open 11 days at the end
    assert got[3][2] == "closed before opened" and got[4][1:3] == (0.0, "closed instantly")
    assert report["file_taken"] == "2013-10-31 00:00:00"
    assert report["usable"] == 4 and report["still_open"] == 1 and report["date_without_time"] == 1
    assert sorted(clean.timed(db)) == [(0.0, True), (0.5, True), (1.5, True), (11.0, False)]


def test_the_real_report(db):
    report = clean.build(db)
    assert report["flags"] == {
        "ok": 104_376,
        "closed instantly": 4_646,
        "closed before opened": 2_047,
    }
    assert report["still_open"] == 50_799 and report["file_taken"] == "2013-10-31 03:00:20"


def test_closed_by_week_shows_a_record_that_loses_old_closures():
    rows = [row(i, "2013-10-07 09:00:00") for i in range(4)]  # first week: none closed
    rows += [row(10 + i, "2013-10-21 09:00:00", "2013-10-22 09:00:00") for i in range(2)]
    rows += [row(20, "2013-10-21 10:00:00")]
    db = tiny(rows)
    clean.build(db)
    weeks = clean.closed_by_week(db, "DOT")
    assert [w["week"] for w in weeks] == ["2013-10-07", "2013-10-21"]
    assert [w["closed"] for w in weeks] == [0.0, round(2 / 3, 4)]
    assert clean.closed_by_week(db, "HPD") == []
