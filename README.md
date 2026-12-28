# 🛡️ SpamShield AI — Intelligent Spam Detection & Threat Analytics Platform

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3b82f6.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-8b5cf6.svg)](https://streamlit.io/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-10b981.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-f59e0b.svg)](LICENSE)

**SpamShield AI** is a full-stack cybersecurity and machine learning threat analytics platform designed to detect SMS and Email spam, phishing attempts, and financial scams with transparent Explainable AI (XAI), separate heuristic URL/domain checks, SQLite audit persistence, and a FastAPI REST service.

> **Project status:** SpamShield AI is being developed into an open-source threat investigation platform. Two applications live here for now:
>
> - **The new platform** in `backend/` and `web/`. It runs, but its interface is still a status page. [Try it with Docker](#new-platform).
> - **The legacy application**, a Streamlit interface that does everything described below. It stays until the platform covers the same features.
>
> Neither has accounts yet, and the legacy application stores analysed messages by default. Run them on a trusted machine and do not expose them to the internet. See the [roadmap](docs/roadmap/README.md) and the [known limitations](docs/architecture/audit-findings.md).

## New platform

With Docker installed, start everything and build the demo model:

```bash
docker compose up --build --detach --wait
```

```bash
docker compose run --rm api python -m spamshield.detection.demo_model
```

Open <http://localhost:3000>, or the API documentation at <http://localhost:8000/api/docs>. The [development guide](docs/development.md) covers running it without Docker.

The rest of this README describes the legacy application.

---

## 1. Problem Statement

SMS phishing (*smishing*) and malicious email campaigns continue to grow in sophistication, combining urgent social engineering tactics, shortened or deceptive URLs, and financial lures. Basic keyword filters generate high false positives (for example, flagging legitimate emails containing documentation links) and lack auditability, model comparison, or operational telemetry.

## 2. Objectives

- Build an end-to-end spam detection platform that splits data before fitting any features. Duplicate messages are not yet removed, so some test messages also appear in training ([details](docs/architecture/audit-findings.md#machine-learning)).
- Automatically train, compare, and select between **Logistic Regression** and **Multinomial Naive Bayes** using TF-IDF unigrams and bigrams.
- Clearly separate **ML predictions** from **heuristic cybersecurity indicators** (URL patterns, urgency cues, financial scam triggers) so benign URLs are never blindly classified as malicious.
- Provide **Explainable AI (XAI)** term contributions and highlighted text inspection.
- Persist detections and model metadata in **SQLite**, expose a **FastAPI** REST API with Swagger docs, and deliver a dark-navy cybersecurity SaaS interface in **Streamlit**.

## 3. Key Features

- **Overview Dashboard**: Real-time KPIs, spam detection rate, active model performance strip, daily threat trends, classification donut chart, and recent SQLite activity.
- **Smart Detection**: Single SMS/Email inspection with probability gauge, confidence score, XAI highlighted text, term weight breakdown, and independent heuristic security checks.
- **Bulk Threat Scanner**: CSV upload, automatic column detection, batch inference, result filtering, and analyzed CSV export.
- **Threat Analytics**: Interactive Plotly dashboards for daily scan trends, SMS vs. Email breakdown, suspicious keyword frequency, and probability score distribution.
- **Detection History**: Parameterized SQLite query engine with text search, channel/classification/confidence filters, full payload inspector, and CSV export.
- **Model Intelligence**: Candidate model comparison chart, held-out test confusion matrix, classification report, custom CSV dataset retraining, and model run audit history.
- **FastAPI REST API**: `POST /predict`, `POST /predict/batch`, `GET /health`, and `GET /stats` with Pydantic validation and Swagger UI (`/docs`).

---

## 4. System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Presentation & API Layer                        │
│   ┌───────────────────────────────┐   ┌──────────────────────────────┐  │
│   │  Streamlit Cybersecurity UI   │   │  FastAPI REST Service (/docs)│  │
│   │  (7 SaaS Operational Pages)   │   │  /predict /batch /health     │  │
│   └───────────────┬───────────────┘   └──────────────┬───────────────┘  │
└───────────────────┼──────────────────────────────────┼──────────────────┘
                    │                                  │
                    ▼                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                       Core Detection & XAI Engine                       │
│   ┌─────────────────────┐   ┌───────────────────┐   ┌────────────────┐  │
│   │ Preprocessing &     │   │ TF-IDF + ML Model │   │ Heuristic Sec. │  │
│   │ Normalization       │──▶│ (LR / Naive Bayes)│   │ URL & Keyword  │  │
│   │ (Regex + Unicode)   │   │ + XAI Attribution │   │ Analyzer       │  │
│   └─────────────────────┘   └─────────┬─────────┘   └───────┬────────┘  │
└───────────────────────────────────────┼─────────────────────┼───────────┘
                                        │                     │
                                        ▼                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        Persistence & Model Storage                      │
│   ┌───────────────────────────────┐   ┌──────────────────────────────┐  │
│   │ SQLite (database/spamshield.db│   │ Joblib Artifact              │  │
│   │  history, models, daily stats)│   │ models/spamshield_model.joblib│  │
│   └───────────────────────────────┘   └──────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

## 5. Technology Stack

- **Language:** Python 3.11+
- **Frontend UI:** Streamlit, Custom CSS (Dark Navy Glassmorphism), Plotly
- **Machine Learning & NLP:** Scikit-learn, TF-IDF Vectorizer, Logistic Regression, Multinomial Naive Bayes, Joblib
- **Data Processing:** Pandas, NumPy
- **Backend API:** FastAPI, Uvicorn, Pydantic
- **Database:** SQLite (parameterized SQL)
- **Testing:** Pytest, HTTPX

---

## 6. Folder Structure

```text
SpamShield-AI/
│
├── backend/                      # New platform: API, worker, migrations
├── web/                          # New platform: Next.js application
├── compose.yaml                  # Runs the new platform
├── scripts/smoke-test.sh         # Checks a running stack
│
├── app.py                        # Streamlit entry point & navigation shell
├── config.py                     # Paths, ML hyperparameters, security heuristics
├── requirements.in, .txt         # Python dependencies: direct, and fully pinned
├── requirements-dev.in, .txt     # The same plus test tools
├── README.md                     # Project documentation
├── .gitignore                    # Git exclusion rules
├── LICENSE                       # MIT License
│
├── .streamlit/
│   └── config.toml               # Dark cybersecurity theme configuration
│
├── dataset/
│   └── README.md                 # Dataset provenance & schema guide
│
├── models/
│   └── .gitkeep                  # Placeholder for local Joblib model artifacts
│
├── ml_engine/
│   ├── __init__.py
│   ├── preprocessing.py          # Text cleaning, validation, dataset normalization
│   ├── urls.py                   # Finds links in message text
│   ├── feature_extraction.py     # TF-IDF (unigrams/bigrams) & lexical telemetry
│   ├── evaluation.py             # Accuracy, Precision, Recall, F1, Confusion Matrix
│   ├── train.py                  # Split, CV selection, Joblib training
│   ├── explainability.py         # Local term contribution XAI & HTML highlighter
│   └── predict.py                # Unified ML inference + distinct security heuristics
│
├── modules/
│   ├── __init__.py
│   ├── dashboard.py              # A. Overview Dashboard
│   ├── detection.py              # B. Smart Detection
│   ├── bulk_analysis.py          # C. Bulk Scanner
│   ├── analytics.py              # D. Threat Analytics
│   ├── history.py                # E. Detection History
│   ├── model_intelligence.py     # F. Model Intelligence & Retraining
│   └── settings.py               # G. Settings & Maintenance
│
├── database/
│   ├── __init__.py
│   └── db_manager.py             # SQLite initialization & parameterized queries
│
├── api/
│   ├── __init__.py
│   └── main.py                   # FastAPI application & endpoints
│
├── utils/
│   ├── __init__.py
│   ├── charts.py                 # Plotly dark-mode visualizations
│   └── helpers.py                # CSS theme, KPI cards, sample scenarios
│
├── docs/
│   ├── architecture/             # Current state, audit, baseline, target
│   ├── decisions/                # Architecture decision records
│   └── roadmap/                  # Phased plan
│
└── tests/
    ├── __init__.py
    ├── conftest.py               # Isolated state and demo model for the suite
    ├── test_detection.py         # ML, heuristic, SQLite, and FastAPI tests
    ├── test_highlighting.py      # Safe rendering of untrusted message text
    ├── test_preprocessing.py     # Preprocessing & dataset normalization tests
    ├── test_training_data.py     # Dataset selection
    └── test_url_heuristics.py    # Link detection and assessment
```

---

## 7. Machine Learning Workflow & Dataset Information

1. **Dataset Acquisition**: On initialization, SpamShield AI attempts to download the public **UCI SMS Spam Collection Dataset** (5,574 real labeled SMS messages: 4,827 legitimate and 747 spam). If the environment is offline, it falls back transparently to a clearly labeled 70-sample **Demonstration Fallback Dataset** (`dataset/demo_sms_spam.csv`).
2. **Preprocessing**: Decodes HTML entities, normalizes Unicode, lowercases text, maps URLs/emails/currency/phone patterns to semantic tokens, removes unnecessary punctuation, and normalizes whitespace.
3. **Split Before Fitting**: Stratified 80/20 train/test split is performed *before* fitting `TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)`.
4. **Model Comparison & Selection**: Evaluates **Logistic Regression** (`class_weight="balanced"`) and **Multinomial Naive Bayes** using 5-fold stratified cross-validation on `X_train` to select the winner by validation F1-score, then reports unbiased metrics on held-out `X_test`.
5. **Retraining**: Any labeled CSV uploaded through **Model Intelligence** undergoes the same pipeline and hot-reloads the active Joblib artifact.

---

## 8. Installation & Usage

### Prerequisites
- Python 3.11 or higher
- `pip` and `venv`

### Setup
```bash
git clone https://github.com/<your-username>/SpamShield-AI.git
cd SpamShield-AI

# Create and activate virtual environment
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Train the Initial Model (Optional — also auto-runs on startup)
```bash
python -m ml_engine.train
```

### Run the Streamlit Application
```bash
streamlit run app.py
```
Open `http://localhost:8501` in your browser.

### Run the FastAPI REST Service
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000
```
- Swagger UI: `http://localhost:8000/docs`
- Health Check: `GET http://localhost:8000/health`
- Stats Endpoint: `GET http://localhost:8000/stats`
- Single Predict: `POST http://localhost:8000/predict`
- Batch Predict: `POST http://localhost:8000/predict/batch`

### Execute Pytest Suite
The suite trains its own demo model in a temporary directory and does not touch your model or history.
```bash
pip install -r requirements-dev.txt
pytest -v
```

---

## 9. Screenshots

Screenshots will be added with the new interface.

## 10. Project Documentation

| Document | Contents |
|---|---|
| [Development guide](docs/development.md) | Running, testing and changing the code |
| [Configuration](docs/configuration.md) | Every setting |
| [API](docs/api.md) | Response format, detection results, error codes |
| [Current state](docs/architecture/current-state.md) | How the legacy application worked at the start of the project |
| [Audit findings](docs/architecture/audit-findings.md) | Known security issues, defects and technical debt |
| [Test baseline](docs/architecture/test-baseline.md) | Test, lint and model results to compare against |
| [Target architecture](docs/architecture/target-architecture.md) | Where the platform is heading |
| [Decision records](docs/decisions/README.md) | Main technical decisions and their reasons |
| [Roadmap](docs/roadmap/README.md) | Phases, order and open items |

## 11. Contribution Guidelines

Contributions are welcome! To contribute:
1. Fork the repository and create a feature branch (`git checkout -b feat/your-feature`).
2. Follow PEP 8 style guidelines and keep functions modular with type hints.
3. Add or update `pytest` tests in `tests/` for any new functionality.
4. Install `requirements-dev.txt`, then run `pytest -v` and ensure all tests pass before opening a Pull Request.
5. Never commit virtual environments (`.venv/`), SQLite databases (`*.db`), or secrets.

## 12. License

Distributed under the **MIT License**. See [LICENSE](LICENSE) for full details.
