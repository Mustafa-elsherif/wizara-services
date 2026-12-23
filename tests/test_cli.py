import io
import json

import pytest

from wizara.cli import main


@pytest.fixture(autouse=True)
def at_root(request, monkeypatch, db):
    monkeypatch.chdir(request.config.rootpath)


def run(*args):
    out = io.StringIO()
    return main(["--data", "data", *args], out=out), out.getvalue()


def test_check_reports_the_open_requests():
    code, text = run("check")
    assert code == 0 and json.loads(text)["still_open"] == 50_799


def test_agencies_are_measured_both_ways():
    code, text = run("agencies")
    lines = text.splitlines()
    assert code == 0 and lines[1].startswith("HPD") and "not reached" in lines[1]


def test_wait_for_one_complaint_and_borough():
    code, text = run("wait", "heating", "--borough", "bronx")
    out = json.loads(text)
    assert code == 0 and out["requests"] == 4_093
    assert out["typical_days_counting_open"] > out["typical_days_closed_only"]
    assert set(out["still_open_after"]) == {"1 day", "3 days", "7 days"}


def test_unknown_complaints_fail_cleanly(capsys):
    assert run("wait", "dragons")[0] == 1
    assert "no requests match" in capsys.readouterr().err


def test_boroughs_compare_one_complaint_with_the_log_rank_test():
    code, text = run("boroughs", "noise")
    out = json.loads(text)
    assert code == 0 and set(out["boroughs"]) == {
        "BRONX",
        "BROOKLYN",
        "MANHATTAN",
        "QUEENS",
        "STATEN ISLAND",
    }
    assert out["log_rank"]["df"] == 4 and out["log_rank"]["p"] < 1e-10


def test_boroughs_for_an_unknown_complaint_fail_cleanly(capsys):
    assert run("boroughs", "Dragons")[0] == 1
    assert "no requests match" in capsys.readouterr().err
