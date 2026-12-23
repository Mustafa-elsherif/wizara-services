# Architecture

```
pinned CSV (GitHub, SHA-256)
        │  data.fetch: size limit, hash check
        ▼
DuckDB `raw` ──► clean.build ──► `requests` table: days, ended, flag, date_only, due_days
        │                                   │
        │                                   ├─► survival: Kaplan-Meier, Greenwood band,
        │                                   │   concordance, IPCW Brier, log-rank
        │                                   ├─► features.load ──► Codes ──► model.Hazard
        │                                   └─► equity.standardized
        ▼
scripts/evaluate.py ──► docs/results.json, data/test_forecasts.npz
scripts/export.py   ──► docs/data.json ──► docs/index.html (static page)
scripts/plot_results.py ──► docs/results.png
cli.py  ──► wizara fetch | check | agencies | wait
```

## Modules

| File | Does |
|---|---|
| `data.py` | Downloads the file from a fixed commit, refuses it unless the size and SHA-256 match, loads ten columns into DuckDB, then turns off file access and locks the configuration. |
| `clean.py` | One SQL statement turns every row into a wait in days and whether it ended. Open requests wait until the moment the file was taken. Flags requests closed before they opened and those closed instantly. `closed_by_week` checks whether a record loses old closures. |
| `survival.py` | Kaplan-Meier with Greenwood's log-minus-log 95% band, the naive median of closed requests, Harrell's concordance in O(n log n), the Brier score with inverse probability of censoring weights, the censoring curve, and the k-sample log-rank test. NumPy and SciPy only. |
| `features.py` | Loads requests into arrays; `where` and `watched_until` give subsets as the record stood on any day. `Codes` learns the common categories from training only, so the test week cannot leak in. |
| `model.py` | Expands each request into one row per interval it was watched through (person-period data) and fits one gradient-boosted classifier for the chance of closing in each interval. Curves come from multiplying the chances of staying open. `GroupKM` gives the per-group baselines. |
| `equity.py` | Puts every borough on the city's mix of complaint types (direct standardisation) and tests each type's boroughs with the log-rank test. |
| `cli.py` | The command line. Prints JSON. |

## Why these choices

- **Survival analysis, not regression on closed requests.** Half the requests are open. Any model trained only on closed ones learns from the fast half.
- **Person-period trees rather than a Cox model.** Waits here are not proportional: street lights close within hours or not for weeks, housing closes on whole days. A discrete-time hazard lets each interval have its own shape, and the trees handle the 165 complaint types without a hand-built design matrix.
- **Intervals** of 1 hour, 4 hours, 1 day, then daily to a week, then 10 and 14 days. Most closures happen in the first day; beyond two weeks the test week cannot say anything.
- **Kaplan-Meier written out** rather than taken from a library, so every number on the page can be traced to a few lines of code, and tests check it against sums worked by hand.

## The page

`docs/` is a static site: HTML, CSS and one script, no build step and no outside requests. Every text node is set with `textContent`, and a Content Security Policy allows scripts, styles and data only from the page's own address, images also from `data:` URIs, and nothing else. The chosen agency or complaint lives in the URL hash, so a view can be shared as a link. It is tested with Playwright at phone and desktop width on every push.

## Security

See [SECURITY.md](../SECURITY.md). In short: one pinned download, checked by hash; a locked database; no network after fetch; no secrets; actions pinned to commit SHAs; CodeQL and Dependabot; the container runs as an unprivileged user.
