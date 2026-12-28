# Test baseline

Recorded on 2026-12-28 against commit `192346d`, in a fresh clone with dependencies installed from `requirements.txt`. Later phases compare against these numbers.

## Automated tests

| Scenario | Python 3.11.18 | Python 3.13.18 |
|---|---|---|
| Fresh clone, no trained model | 13 passed, **1 failed** | 13 passed, **1 failed** |
| After `python -m ml_engine.train` | 14 passed | 14 passed |

The failure is `tests/test_detection.py::test_fastapi_endpoints`. It asserts that a model is loaded, but nothing in the suite puts one at the default path. This is an existing test-isolation problem (T1), not a regression.

To reproduce the passing baseline:

```bash
pip install -r requirements.txt
python -m ml_engine.train
pytest -q
```

Statement coverage after training is 45% overall. `ml_engine/predict.py` is at 91%, `database/db_manager.py` at 73%, `api/main.py` at 77%, `ml_engine/train.py` at 25%, and all Streamlit code at 0%.

## Application checks

These were run by hand on Python 3.13 with the demo model.

| Check | Result |
|---|---|
| All seven Streamlit pages render, empty and with data | No exceptions |
| Smart Detection analyses a phishing sample | Works |
| `GET /health`, `GET /stats` | 200 |
| `POST /predict`, `POST /predict/batch` | 200 |
| `POST /predict` with blank text | 422 |
| `POST /predict` with a backslash inside a URL | **500** (D1) |

CSV upload, CSV export, retraining and history clearing in the Streamlit interface were read but not exercised.

## Static checks

The repository configures none of these tools, so the numbers come from tool defaults.

| Tool | Result |
|---|---|
| Ruff 0.17.8 | 39 findings, 11 of them safely auto-fixable |
| Ruff format | 19 of 29 files would change |
| mypy, on `api`, `config.py`, `database`, `ml_engine` | 2 errors, both in `database/db_manager.py` |
| pip-audit | 1 advisory: CVE-2026-137940 in `pillow` 13.0.0, a transitive dependency with no fixed version listed |
| Search for hardcoded credentials | None found |

## Model metrics

| Training data | Selected model | Test rows | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|---|---|
| Demo dataset, 70 rows | Logistic Regression | 14 | 0.857 | 0.778 | 1.000 | 0.875 | 0.959 |
| UCI SMS, as the code loads it (5,572 rows) | Logistic Regression | 1,115 | 0.987 | 0.972 | 0.933 | 0.952 | 0.991 |
| UCI SMS, duplicates removed (5,107 rows) | Logistic Regression | 1,022 | 0.987 | 0.958 | 0.934 | 0.946 | 0.997 |

How to read these:

- The demo row shows that the pipeline runs. Fourteen test messages say nothing about real performance.
- The UCI rows describe English SMS messages collected before 2012. They are not evidence of performance on email, on phishing or on current campaigns.
- The third row is the fairer baseline, because it removes messages that appear in both splits (M1).

`archive.ics.uci.edu` was not reachable from the audit environment, so the UCI rows were measured with a [public mirror](https://raw.githubusercontent.com/justmarkham/pycon-2016-tutorial/master/data/sms.tsv). Its row and class counts match the documented dataset: 5,574 messages, 4,827 legitimate and 747 spam. The mirror file is not part of this repository.

## Not measured

- Docker images, because the repository has none.
- Load and concurrency behaviour.
- Calibration (Brier score, reliability) and PR-AUC, which the code does not compute.
- Near-duplicate leakage. Only exact matches after cleaning were counted.
