# Wizara · وزارة

Honest waiting times for city service requests. Wizara measures how long New York's 311 requests really wait, counting the half that are still open, forecasts each new request's chance of still being open after 1, 3 and 7 days, and shows which boroughs differ once you compare like with like.

[![ci](https://github.com/Mustafa-elsherif/wizara-services/actions/workflows/ci.yml/badge.svg)](https://github.com/Mustafa-elsherif/wizara-services/actions/workflows/ci.yml)
[![security](https://github.com/Mustafa-elsherif/wizara-services/actions/workflows/security.yml/badge.svg)](https://github.com/Mustafa-elsherif/wizara-services/actions/workflows/security.yml)
[![licence](https://img.shields.io/badge/licence-MIT-ffcf6e)](LICENSE)

One month of New York City 311: 111,069 requests to 26 agencies about 165 kinds of problem, from broken street lights to no heat. Half of them were still open when the file was taken. Kaplan-Meier, the log-rank test and the Brier score are written out in NumPy, and a discrete-time hazard model made of gradient-boosted trees is tested on a week it never saw.

[**Open the dashboard**](https://mustafa-elsherif.github.io/wizara-services/) · [Evaluation](docs/evaluation.md) · [Model card](docs/model_card.md)

![The dashboard over a Manhattan street: a heating complaint in the Bronx, the chance it is still open by day, counting open requests, against the closed ones only](docs/images/dashboard.webp)

*Wizara* (وزارة) is Arabic for a ministry. The dashboard is glass over the city it measures: a cast-iron street lamp at 15th Street and 9th Avenue in Manhattan, the kind of thing a 311 call is about, sharp in the header and a blur of brick and sky behind every panel. It is set in Public Sans, the typeface of the U.S. Web Design System.

<p align="center"><img src="docs/images/phone.webp" width="300" alt="The dashboard on a phone"></p>

## What it found

![How well are requests ranked by how long they wait?. C-index at three days on an unseen week. 0.5 is chance.](docs/diagrams/results.webp)

- **The usual way of measuring this is six times too fast.** The median wait of closed requests is 0.62 days. Counting the requests still open, it is 4.0 days. The gap is widest where service is slowest: for housing, the closed ones took a median of 2 days while most housing requests were never closed in the file.
- **The record itself is faulty, and the faults are reported, not hidden.** 2,047 requests closed before they were opened, 40,517 carry a date without a time, and the file loses closures of older housing requests: 13% of those made the week of 7 October are closed against 36% of those made the week of 21 October.
- **Knowing the complaint type is most of the forecast.** Trees ranking requests by their chance of being open after 3 days reach a C-index of 0.839 [0.837–0.841], against 0.818 for one curve per complaint type and 0.759 per agency. They also over-forecast: 50% open after a week against 42% observed.
- **The Bronx looks slowest because of what it reports.** 63% of its requests are open after 3 days against 48% in Queens. Put every borough on the city's mix of complaints and the Bronx drops to 54%, while Queens rises to 57.5%. Within the same complaint type the boroughs still differ for 22 of 25 types (log-rank, p < 0.01).

| On the test week, 17 to 23 October 2013 | |
|---|---|
| Requests | 29,017, watched for at least 7 days |
| Ranking (C-index at 3 days) | 0.839 trees; 0.818 by complaint type; 0.759 by agency; 0.5 city-wide |
| Brier at 1 / 3 / 7 days | 0.076 / 0.113 / 0.126 trees; 0.229 / 0.251 / 0.246 city-wide |
| Open after 7 days | 50% forecast, 42% observed |
| Requests closed by their due date | 86% of 26,170 whose due date had passed |

![Naive against honest waits by agency, and boroughs on the same mix of complaints](docs/results.png)

## Run it

```bash
git clone https://github.com/Mustafa-elsherif/wizara-services && cd wizara-services
pip install .
wizara fetch                          # the pinned file, checked by hash (55 MB)
wizara check                          # what cleaning found
wizara agencies                       # every agency's wait, measured both ways
wizara wait HEATING --borough BRONX   # one complaint, one borough
wizara boroughs Noise                 # one complaint in every borough, with the log-rank test
python -m http.server --directory docs 8000
```

Or in a container, with the data checked at build time and no network afterwards:

```bash
docker build -t wizara . && docker run --rm --network none wizara wait "Street Light Condition"
```

To repeat the evaluation: `pip install -e ".[dev]"`, `python scripts/evaluate.py` (about a minute), `python scripts/export.py`, `python scripts/plot_results.py`, `pytest`.

## How it works

![How it works. 111,069 requests: One month of New York’s 311. Still open?: Half were. They count, up to the moment of the file. Kaplan–Meier: The share still waiting after each day. Hazard trees: For a new request, day by day. Like with like: Boroughs compared on the same mix of complaints.](docs/diagrams/how-it-works.webp)

| Step | File |
|---|---|
| Pinned file, hash check, locked database | [`data.py`](src/wizara/data.py) |
| Waits, censoring at the moment the file was taken, faulty rows | [`clean.py`](src/wizara/clean.py) |
| Kaplan-Meier, Greenwood band, C-index, IPCW Brier, log-rank | [`survival.py`](src/wizara/survival.py) |
| What is known when a request is made, learned on training only | [`features.py`](src/wizara/features.py) |
| Discrete-time hazard trees and per-group baselines | [`model.py`](src/wizara/model.py) |
| Boroughs on the city's mix of complaints | [`equity.py`](src/wizara/equity.py) |

See [data](docs/DATA.md), [evaluation](docs/evaluation.md), [architecture](docs/architecture.md), the [model card](docs/model_card.md) and [security](SECURITY.md).

## The page

`docs/` is a static dashboard with no build step and no outside requests: pick an agency or a complaint and a borough and it shows the chance of still being open by day with its 95% band, the naive curve beside it, the trees' forecast for that kind of request, the flow of requests made and closed each day, the borough comparison, the forecasters' scores and calibration, and everything wrong with the record. A view can be shared as a link.

## بالعربية

وزارة يقيس كم ينتظر طلب الخدمة الحكومية فعلا في مدينة نيويورك، مع احتساب نصف الطلبات التي لم تغلق بعد بدلا من تجاهلها. الطريقة المعتادة، أي حساب متوسط الطلبات المغلقة فقط، تجعل الانتظار أقصر بست مرات من حقيقته. المشروع يتنبأ باحتمال بقاء كل طلب جديد مفتوحا بعد يوم وثلاثة أيام وأسبوع، ويقارن الأحياء الخمسة بعد توحيد نوع الشكاوى، ويعرض بصراحة عيوب السجل نفسه وأخطاء النموذج.

## Credits

Data: New York City 311 Service Requests, NYC Open Data, October 2013 extract via Julia Evans's [pandas cookbook](https://github.com/jvns/pandas-cookbook). Methods: Kaplan and Meier (1958), Greenwood (1926), Mantel (1966), Harrell et al. (1982), Graf et al. (1999). Photograph: a lamp post at 15th Street and 9th Avenue, Manhattan, by Tdorante10, CC BY-SA 4.0. Typeface: Public Sans, SIL Open Font License. See [CREDITS.md](CREDITS.md). Code: MIT, Mustafa ElSherif.
