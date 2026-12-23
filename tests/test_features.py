import numpy as np

from wizara import clean, features


def test_watching_until_an_earlier_moment_hides_later_closings(db):
    clean.build(db)
    r = features.load(db)
    moment = np.datetime64("2013-10-17T00:00:00")
    before = r.where(r.created < moment)
    seen = before.watched_until(moment)
    assert seen.ended.sum() < before.ended.sum()
    age = (moment - before.created).astype("timedelta64[s]").astype(float) / 86400
    assert (seen.days <= age + 1e-9).all()
    kept = seen.ended
    assert np.array_equal(seen.days[kept], before.days[kept])


def test_codes_come_from_training_only(db):
    clean.build(db)
    r = features.load(db)
    first = r.where(r.created < np.datetime64("2013-10-10"))
    codes = features.Codes(first)
    x = codes.matrix(r)
    assert x.shape == (len(r.id), len(features.NAMES))
    assert (x[:, 0] <= codes.other("agency")).all()


def test_the_time_of_day_is_unknown_for_midnight_stamps(db):
    clean.build(db)
    r = features.load(db)
    hour = r.x_numbers[:, 1]
    date_only = r.x_numbers[:, 2] == 1
    assert np.isnan(hour[date_only]).all() and not np.isnan(hour[~date_only]).any()
