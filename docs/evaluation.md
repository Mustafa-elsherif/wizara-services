# Evaluation

`python scripts/evaluate.py` repeats everything below in about a minute on a laptop and writes `docs/results.json`. CI runs it again on every push and fails if any number moves by more than 1% (counts of data must match exactly).

## The question

How long will a new request wait, and what is the chance it is still open after 1, 3 and 7 days? Half the requests in the file are still open, so this is a survival question: an open request that is 5 days old tells us its wait is longer than 5 days, and that is information, not a gap.

## Split

| | Requests made | Record as it stood | Requests | Closed |
|---|---|---|---|---|
| Train | 4 to 16 October | 17 October 00:00 | 45,329 | 22,344 by the 17th |
| Test | 17 to 23 October | 31 October 03:00 (file taken) | 29,017 | 17,140 |

Training requests are cut off at the split: a request closed on the 20th counts in training as still open on the 17th. Nothing from after the split reaches the model. Every test request was watched for at least 7 days, so the 7-day questions can be answered for all of them. No setting was chosen by looking at the test week.

## Forecasters

| | How it forecasts |
|---|---|
| Kaplan-Meier for everyone | One curve for the whole city. The baseline: it ranks no one. |
| Kaplan-Meier by agency | One curve per agency; agencies with fewer than 30 training requests get the city-wide curve. |
| Kaplan-Meier by complaint type | One curve per complaint type, with the same fallback. |
| Hazard trees | Gradient-boosted trees on person-period rows: the chance of closing in each of 11 intervals, given the request is still open. Agency, complaint, detail, place and borough (top categories learned on training only), weekday, hour, whether the time stamp is a date only, days until due, and how many requests of the same kind came in the day before. |

## Metrics

- **Concordance (C-index) at 3 days**: of two requests where one closed first, how often did the forecaster give the quicker one the lower chance of being open after 3 days. 0.5 is chance. Computed in O(n log n) with a Fenwick tree and checked against the brute-force definition in the tests. The interval is 100 bootstrap resamples of the test week.
- **Brier score at 1, 3 and 7 days**, weighted by the inverse chance of still being watched (Graf et al., 1999), so open requests count without bias. Lower is better.
- **Calibration**: test requests are split into ten equal groups by forecast; the forecast in each is set against the Kaplan-Meier share actually still open after 3 days.

## Results on the test week

| | C-index at 3 days | Brier, 1 day | 3 days | 7 days |
|---|---|---|---|---|
| Hazard trees | **0.839** [0.837–0.841] | **0.076** | **0.113** | **0.126** |
| Kaplan-Meier by complaint type | 0.818 [0.815–0.820] | 0.104 | 0.124 | 0.131 |
| Kaplan-Meier by agency | 0.759 [0.757–0.763] | 0.133 | 0.177 | 0.186 |
| Kaplan-Meier for everyone | 0.500 | 0.229 | 0.251 | 0.246 |

The trees rank requests better than any curve and their Brier scores are lowest at every horizon. Most of the gain over the city-wide curve comes from simply knowing the complaint type; the trees add a further two points of concordance.

## What does not work

- **The trees forecast too many open requests.** On average they say 50% of test requests will still be open after 7 days; 42% were. The middle of the calibration plot is off by up to 17 points (forecast 56%, observed 39%). Requests made in the second half of October closed faster than those of the first half, which is all the model saw: on the full record, 46% of 4–16 October requests were open after a week, against 42% of 17–23 October ones; the lost housing closures below may also play a part. Every forecaster shares this bias; the complaint-type curves are off by less (47% forecast).
- **Housing is measured on a flawed record.** The file loses closures of older housing requests (see [DATA.md](DATA.md)). Both training and test labels come from the same record, so the scores above measure how well Wizara forecasts the record, and for housing the record overstates waits.
- **Weather, holidays and staffing are not in the data**, and the test week is one week of one month. These numbers say nothing about other seasons.

## Naive against honest waits

The usual summary of a 311 file averages the closed requests. Over the whole month:

| | Median wait |
|---|---|
| Closed requests only | 0.62 days |
| Kaplan-Meier, counting open requests | 4.0 days |

The naive number is more than six times too short, and the gap is worst exactly where service is slowest: for housing the naive median is 2 days, while more than half of housing requests were still open when the file was taken.

## Boroughs

Raw borough figures mix up service with what people report: 58% of Bronx requests are housing complaints, which are slow everywhere, against 22% in Queens. `equity.standardized` gives every borough the city's mix of the 25 complaint types common in all five (80.8% of requests) and asks what share would still be open after 3 days.

| Borough | As they are | On the city's mix |
|---|---|---|
| Bronx | 63% | 54% |
| Brooklyn | 55% | 54% |
| Manhattan | 57% | 57% |
| Queens | 48% | 57.5% |
| Staten Island | 51% | 53% |

The Bronx's apparent disadvantage is mostly its mix of complaints; Queens looks fast only because its complaints are quick ones. Within complaint types the boroughs still differ: a log-rank test per type finds a difference at p < 0.01 for 22 of the 25, largest for overgrown trees, traffic signals, noise and heating. These are differences in the record, not proof of unequal treatment: place types, building ages and how each borough's offices close requests all differ.
