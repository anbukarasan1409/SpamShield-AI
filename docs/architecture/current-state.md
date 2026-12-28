# Current state

What SpamShield AI is at commit `192346d` (2026-12-02), before any platform work. Findings and their evidence are in [audit-findings.md](audit-findings.md); test results are in [test-baseline.md](test-baseline.md).

## Summary

The repository is a working single-node Python application of about 4,000 lines. It classifies short English messages as spam or legitimate, explains the result, and stores it in SQLite. It has two entry points that share the same code: a Streamlit interface and a FastAPI service.

It has no accounts, no tenancy, no background jobs, no external threat intelligence, no email file parsing, no investigations and no graph. Those are new work, not migrations.

## Components

```text
 Browser ──► app.py (Streamlit)          API client ──► api/main.py (FastAPI)
                │                                          │
                ▼                                          │
            modules/*  (7 pages)                           │
                │                                          │
                ├──────────────► ml_engine/predict.py ◄────┘
                │                   │        │
                │                   │        └─► ml_engine/train.py ──► dataset/ (UCI download or demo)
                │                   │                  │
                │                   ▼                  ▼
                │             models/spamshield_model.joblib
                ▼                   │
            database/db_manager.py ◄┘  (predict and train both write here)
                │
                ▼
            database/spamshield.db (SQLite)
```

| Area | Files | What it does |
|---|---|---|
| Entry points | `app.py`, `api/main.py` | Streamlit shell with seven pages; FastAPI with four endpoints |
| Pages | `modules/` | Dashboard, detection, bulk scan, analytics, history, model intelligence, settings |
| ML | `ml_engine/` | Cleaning, TF-IDF, training, evaluation, inference, term attribution |
| Heuristics | `ml_engine/predict.py`, `config.py` | Keyword lists and URL pattern checks, scored separately from the model |
| Persistence | `database/db_manager.py` | SQLite schema creation and parameterised queries |
| Presentation helpers | `utils/` | Plotly figures, CSS theme, sample messages |
| Tests | `tests/` | 14 tests covering preprocessing, prediction, SQLite and the API functions |

## API

All endpoints are unversioned and unauthenticated.

| Method and path | Purpose | Notes |
|---|---|---|
| `GET /health` | Model and database status | Creates the schema as a side effect |
| `GET /stats` | Aggregate counts and active model metrics | Public |
| `POST /predict` | Analyse one message, up to 20,000 characters | Stores the message unless `save_history` is `false` |
| `POST /predict/batch` | Analyse up to 500 messages synchronously | Same storage default |

## Database

SQLite, created on demand by `init_db()`. There are no migrations.

| Table | Contents |
|---|---|
| `detection_history` | One row per analysis, including the full raw and cleaned message |
| `model_registry` | One row per training run, with metrics as JSON and an `is_active` flag |
| `analysis_stats` | Daily counters, maintained alongside `detection_history` |

Primary keys are auto-increment integers. No row has an owner.

## Machine learning pipeline

1. **Data.** Downloads the UCI SMS Spam Collection. On any failure it falls back to 70 example messages written into `train.py`.
2. **Cleaning.** Unescapes HTML, normalises Unicode, lowercases, and replaces URLs, emails, amounts and phone numbers with tokens.
3. **Split.** Stratified 80/20 split made before the vectoriser is fitted.
4. **Candidates.** TF-IDF word unigrams and bigrams (up to 6,000 features) with Logistic Regression and Multinomial Naive Bayes.
5. **Selection.** Best F1 from up to 5-fold cross-validation on the training split, then metrics on the held-out split.
6. **Artifact.** One joblib file, overwritten on every training run.

Training also runs automatically when the model file is missing, both at startup and inside a prediction request.

A result already keeps `spam_probability` (model) apart from `heuristic_score` (rules). `risk_level` combines the two with fixed thresholds.

## What to keep

| Asset | Why | Destination |
|---|---|---|
| Separation of model probability and heuristic score | It is already the principle the platform needs | Detection result contract |
| `clean_text` and label/column normalisation | Tested and independent of the interface | Detection module, unchanged at first |
| TF-IDF candidates and leak-aware selection order | A sound baseline to compare later models against | Training module, with deduplication added |
| Linear term attribution | Exact for these models and cheap | Explanations, returned as data rather than HTML |
| Keyword and URL rule lists | Useful starting rules | Heuristics module, with matching rebuilt |
| Demo dataset labelling (`is_demo`) | Demo models are never presented as real | Model metadata |
| Existing tests | They describe current behaviour | Regression suite for the legacy application |
| Streamlit application | Works today on every page | Kept as the legacy interface until parity |

## What to replace

| Current | Reason |
|---|---|
| SQLite and `CREATE TABLE IF NOT EXISTS` | No migrations, ownership or concurrent writers |
| Training at startup and during requests | Slow, unpredictable, and depends on the network |
| Server-rendered `highlighted_html` | Mixes untrusted text with markup; see S1 |
| Synchronous batch endpoint | Holds a worker for the whole batch and reports no progress |
| Navy and gradient theme | Does not match the new design direction |

## Licensing

The code is MIT licensed, with copyright held by "SpamShield AI Contributors". MIT suits the open-source goal, so no change is proposed. Any change would need the agreement of the repository owner and other contributors.

The UCI dataset is downloaded at run time and is excluded from Git. A UCI mirror page lists it as CC BY 4.0, while Hugging Face copies tag the licence as unknown. Confirm it on the [UCI dataset page](https://archive.ics.uci.edu/dataset/228/sms+spam+collection) before redistributing the data or a model trained on it.
