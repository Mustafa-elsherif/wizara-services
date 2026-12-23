# Contributing

```bash
pip install -e ".[dev]"
wizara fetch
pytest
ruff check . && ruff format --check .
python tests/browser_smoke.py            # needs Playwright and Chrome
```

Choose between changes on the training requests (made 4 to 16 October) only, for example by holding out their last few days. The week of 17 to 23 October is the test; CI repeats the evaluation and fails if a number moves by more than 1% or a count of data changes at all. If a change was tried on the test week first, say so in [evaluation.md](docs/evaluation.md).

Some rules a change must keep:

- An open request is a censored wait, never a missing one. Nothing may drop it or treat its age as its wait.
- Nothing known only after a request was made may reach its features. `tests/test_features.py` checks that the record as it stood on a day hides later closings.
- Categories are learned from training requests only.
- Changes to `survival.py` must still match the sums worked by hand and SciPy's log-rank test in `tests/test_survival.py`.
- The page sets text with `textContent` only and loads nothing from outside its own address.
