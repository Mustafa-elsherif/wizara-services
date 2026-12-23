# Model card: Wizara hazard trees

## What it is

A discrete-time survival model for New York City 311 service requests. For a new request it gives the chance the request is still open after each of 11 intervals, from one hour to 14 days. One scikit-learn `HistGradientBoostingClassifier` (300 iterations, learning rate 0.08, 63 leaves, at least 50 rows per leaf, native categorical splits) is fitted on person-period rows: one row per request per interval it was watched through, labelled 1 in the interval where it closed.

## Inputs

Agency, complaint type, descriptor, location type and borough (the 20, 80, 200, 40 and 6 most common in training; anything rarer or unseen shares an "other" code), weekday and hour made (no hour when the stamp is a date only), whether the time stamp is a date only, days until the due date (missing for most), and how many requests of the same complaint type the city received in the 24 hours before. No names, addresses, coordinates or free text are used.

## Intended use

- Explaining how long a kind of request tends to wait, counting the ones still open.
- Comparing forecasters for censored waiting times as a teaching and portfolio example.
- A starting point for an agency analyst with a current extract of the same columns.

## Not for

- Promising a resident when a request will be closed. The forecasts are for groups of requests and are not calibrated for individual promises (see below).
- Judging an agency, office or borough. The record has known faults, and differences between boroughs within a complaint type are not evidence of unequal treatment by themselves.
- Any month other than October 2013 without retraining and re-evaluating.

## Training and test data

311 requests made 4 to 16 October 2013, as the record stood on 17 October (45,329 requests), and a test week of 17 to 23 October watched until 31 October (29,017 requests). See [DATA.md](DATA.md).

## Performance on the test week

| | Hazard trees | Best curve (by complaint type) |
|---|---|---|
| C-index at 3 days | 0.839 [0.837–0.841] | 0.818 [0.815–0.820] |
| Brier, 1 / 3 / 7 days | 0.076 / 0.113 / 0.126 | 0.104 / 0.124 / 0.131 |
| Forecast open after 7 days, average | 50% | 47% |
| Observed open after 7 days (Kaplan-Meier) | 42% | 42% |

## Limitations and risks

- **Over-forecasts open requests by about 8 points at 7 days.** In the middle of the range the gap is up to 17 points. Treat the forecasts as pessimistic.
- **Housing labels are faulty.** The file loses closures of older housing requests and records no housing closure later than 4 days. The model learns this record, so its housing forecasts are too slow.
- **40,517 requests carry a date without a time.** Their waits are known only to the day; the model is told which ones these are.
- **One month of 2013.** Staffing, weather, budgets and the 311 system itself have changed since.
- **Borough is an input.** It improves the forecasts, and it means the model reproduces whatever differences between boroughs exist in the record. Anyone using it to allocate service should check the borough comparison in [evaluation.md](evaluation.md) first.

## Author

Mustafa ElSherif. MIT licence. Data: NYC Open Data.
