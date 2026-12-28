"""Model training, dataset acquisition, comparison, and Joblib persistence for SpamShield AI."""

from __future__ import annotations

import io
import logging
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
import requests
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from config import (
    CV_FOLDS,
    DEMO_DATASET_CSV,
    MODEL_PATH,
    RANDOM_STATE,
    SMS_DATASET_CSV,
    TEST_SIZE,
    UCI_SMS_ZIP_URL,
)
from database.db_manager import save_model_run
from ml_engine.evaluation import evaluate_model, select_best_model
from ml_engine.feature_extraction import build_tfidf_vectorizer
from ml_engine.preprocessing import batch_clean_texts, normalize_dataset_columns

logger = logging.getLogger(__name__)

_DEMO_MESSAGES: list[tuple[str, str]] = [
    # Legitimate SMS & Email examples (including benign URLs to prevent URL bias)
    ("ham", "Hey, are we still meeting at 6pm near the coffee shop?"),
    ("ham", "Your dental appointment is confirmed for tomorrow at 10:30 AM."),
    ("ham", "I pushed the latest pull request, check https://github.com/python/cpython when free."),
    ("ham", "Can you send me the quarterly budget spreadsheet before Friday?"),
    ("ham", "Mom called and asked if you are coming over for dinner tonight."),
    ("ham", "Here is the official Python docs page I mentioned: https://docs.python.org/3/"),
    ("ham", "Thanks for your order! Your package #4821 has shipped via standard delivery."),
    ("ham", "Reminder: Team standup moved to Conference Room B at 9:15."),
    ("ham", "Running 10 minutes late because of traffic, start without me."),
    ("ham", "Did you finish reviewing the architecture diagram for the Q3 release?"),
    ("ham", "Let's grab lunch around noon, let me know what works for you."),
    ("ham", "The seminar slides are uploaded here: https://ocw.mit.edu/courses/mathematics/"),
    ("ham", "Happy birthday! Wishing you a wonderful year ahead."),
    ("ham", "Please bring your ID badge to the front desk to renew building access."),
    ("ham", "Your electricity bill for March is $64.20 and autopay is scheduled for the 15th."),
    ("ham", "I am at the grocery store, do we need milk or eggs?"),
    ("ham", "See you at the gym at 7 AM tomorrow morning!"),
    ("ham", "Our support team received your ticket #9012 and will respond within one business day."),
    ("ham", "The weather forecast says rain this weekend, so let's plan an indoor movie."),
    ("ham", "Can you review my resume draft when you have a spare moment?"),
    ("ham", "Conference registration confirmed. Receipt attached for your expense report."),
    ("ham", "Just landed safely at the airport, heading to the hotel now."),
    ("ham", "Read the release notes at https://fastapi.tiangolo.com/release-notes/ for details."),
    ("ham", "Don't forget to submit your timesheet before 5 PM today."),
    ("ham", "Great presentation today! Everyone in engineering liked the metrics breakdown."),
    ("ham", "Your library book 'Designing Data-Intensive Applications' is due next Monday."),
    ("ham", "Let's schedule a quick 15-minute sync tomorrow afternoon."),
    ("ham", "Sorry I missed your call, I was in a client workshop. Calling back soon."),
    ("ham", "The server maintenance window completed smoothly with zero downtime."),
    ("ham", "Check out the weekend hiking trail map on https://www.nps.gov/index.htm"),
    ("ham", "I left the spare keys on the kitchen counter."),
    ("ham", "Invoice #2026-14 from Acme Hosting has been paid in full. Thank you."),
    ("ham", "Could you share the meeting notes from yesterday's design review?"),
    ("ham", "Happy Friday! Hope you have a relaxing weekend."),
    ("ham", "Your doctor's lab results are ready in the patient portal."),
    # Spam / Phishing / Scam examples
    ("spam", "URGENT! Your bank account has been suspended. Verify now at http://secure-bank-login.xyz/verify"),
    ("spam", "Congratulations! You have WON a $1,000,000 lottery prize! Claim now via bit.ly/claim-cash"),
    ("spam", "FREE entry to win a brand new iPhone! Text WIN to 88442 immediately!"),
    ("spam", "Final warning: Your PayPal account is locked. Click here to update payment within 24 hours."),
    ("spam", "You are selected for a guaranteed $5000 loan approved today! No credit check. Apply now!"),
    ("spam", "ACT NOW: Limited time crypto investment with 300% guaranteed return! Send Bitcoin today."),
    ("spam", "Security Alert: Unauthorized login detected. Confirm identity immediately at http://192.168.10.5/auth"),
    ("spam", "Claim your FREE $500 Amazon gift card! Tap link http://tinyurl.com/free-gift99 before it expires today!"),
    ("spam", "IRS Notice: You have an unclaimed tax refund of $1,840. Submit your bank PIN and OTP to claim."),
    ("spam", "WINNER! Reply YES with your credit card CVV to receive your luxury vacation reward!"),
    ("spam", "Hot singles in your area want to chat now! Click here for instant free access."),
    ("spam", "Your package delivery failed due to unpaid customs fee. Pay $2.99 at http://fedex-fee.top/pay"),
    ("spam", "Earn $4,500 per week working from home! No experience needed. Click here to start now!"),
    ("spam", "ALERT: Unusual sign-in on your Microsoft account. Reset password immediately at http://ms-verify.click"),
    ("spam", "You have 1 new voicemail from unknown number. Download attachment or call +1-800-555-0199 now!"),
    ("spam", "Exclusive VIP casino bonus: Deposit $10 and get $500 FREE CASH instantly! Play now!"),
    ("spam", "Final Notice: Electricity service will be disconnected today unless you pay processing fee immediately."),
    ("spam", "Congratulations, your mobile number won £250,000 in the UK National Draw! Email claim@prize-win.icu"),
    ("spam", "Netflix billing failed! Update your credit card within 12 hours at http://netflix-billing.tk/login"),
    ("spam", "Get cheap prescription meds online 80% OFF! Fast discreet shipping, no prescription required!"),
    ("spam", "URGENT wire transfer required for inheritance release of $4.5M. Reply with full name and bank details."),
    ("spam", "You have been pre-approved for a $25,000 business grant! Pay $49 processing fee to unlock funds."),
    ("spam", "Apple ID suspended due to suspicious activity. Verify your account now at http://apple-support.buzz"),
    ("spam", "STOP paying high insurance! Claim your free cash quote and $200 gift card today!"),
    ("spam", "Binance Security: Withdrawal of 2.4 BTC pending. Cancel now at http://binance-security.xyz"),
    ("spam", "Win a FREE cruise for two! Call 09061701461 immediately to claim your prize code 8831!"),
    ("spam", "Your Chase debit card has been temporarily frozen. Reply with your OTP code to reactivate."),
    ("spam", "Double your money in 48 hours with our AI crypto trading bot! Limited spots, invest now!"),
    ("spam", "Last chance! 90% discount on luxury watches ends tonight. Order at http://bit.ly/lux-deals-now"),
    ("spam", "DHL Express: Your parcel is held at warehouse. Confirm address and pay $1.50 fee at http://dhl-track.ml"),
    ("spam", "Congratulations! You qualified for government debt relief. Call now to wipe out 100% of your debt!"),
    ("spam", "Important Tax Rebate Notification: Click here to claim $920 directly to your bank account."),
    ("spam", "FREE ringtones and unlimited mobile games! Text PLAY to 80082 now, £1.50/msg."),
    ("spam", "WARNING: Your computer is infected with spyware! Call Microsoft Support Toll-Free immediately!"),
    ("spam", "Secret millionaire formula revealed! Claim your free starter kit before this offer expires today!"),
]


def ensure_demo_dataset(path: Path = DEMO_DATASET_CSV) -> Path:
    """Create the clearly labeled demonstration fallback dataset if it does not exist."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        df = pd.DataFrame(_DEMO_MESSAGES, columns=["label", "message"])
        df.to_csv(path, index=False, encoding="utf-8")
    return path


def download_uci_sms_dataset(target_csv: Path = SMS_DATASET_CSV, timeout: int = 20) -> Path:
    """Download the official UCI SMS Spam Collection dataset and store it as CSV."""
    target_csv.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(UCI_SMS_ZIP_URL, timeout=timeout)
    response.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(response.content)) as zf:
        member_name = next(
            (name for name in zf.namelist() if name.lower().endswith("smsspamcollection")),
            None,
        )
        if member_name is None:
            raise FileNotFoundError("SMSSpamCollection file not found inside UCI archive.")

        with zf.open(member_name) as raw_file:
            df = pd.read_csv(
                raw_file,
                sep="\t",
                header=None,
                names=["label", "message"],
                encoding="utf-8",
                on_bad_lines="skip",
            )

    df = df.dropna(subset=["label", "message"]).reset_index(drop=True)
    df.to_csv(target_csv, index=False, encoding="utf-8")
    return target_csv


def load_training_dataset(allow_download: bool = True) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load the UCI SMS Spam Collection dataset if available, else demonstration fallback."""
    if SMS_DATASET_CSV.exists():
        df = pd.read_csv(SMS_DATASET_CSV, encoding="utf-8")
        return df, {
            "dataset_name": "UCI SMS Spam Collection",
            "dataset_source": str(SMS_DATASET_CSV),
            "is_demo": False,
        }

    raw_tsv = SMS_DATASET_CSV.parent / "SMSSpamCollection"
    if raw_tsv.exists():
        df = pd.read_csv(raw_tsv, sep="\t", header=None, names=["label", "message"], encoding="utf-8")
        df.to_csv(SMS_DATASET_CSV, index=False, encoding="utf-8")
        return df, {
            "dataset_name": "UCI SMS Spam Collection",
            "dataset_source": str(SMS_DATASET_CSV),
            "is_demo": False,
        }

    if allow_download:
        try:
            downloaded = download_uci_sms_dataset(SMS_DATASET_CSV)
            df = pd.read_csv(downloaded, encoding="utf-8")
            return df, {
                "dataset_name": "UCI SMS Spam Collection",
                "dataset_source": f"UCI ML Repository ({UCI_SMS_ZIP_URL})",
                "is_demo": False,
            }
        except Exception as exc:
            logger.warning("Could not download the UCI dataset, using the 70-row demo dataset instead: %s", exc)

    demo_path = ensure_demo_dataset(DEMO_DATASET_CSV)
    df = pd.read_csv(demo_path, encoding="utf-8")
    return df, {
        "dataset_name": "Demo Fallback Dataset (70 samples)",
        "dataset_source": f"Offline demonstration fallback ({demo_path})",
        "is_demo": True,
    }


def _build_candidate_models(sample_count: int) -> dict[str, Any]:
    """Instantiate candidate scikit-learn classifiers for comparison."""
    return {
        "Logistic Regression": LogisticRegression(
            max_iter=1000,
            C=2.0,
            class_weight="balanced",
            random_state=RANDOM_STATE,
        ),
        "Multinomial Naive Bayes": MultinomialNB(alpha=0.5),
    }


def train_and_select_model(
    df: pd.DataFrame,
    dataset_name: str = "Custom Dataset",
    dataset_source: str = "User Uploaded CSV",
    is_demo: bool = False,
    model_path: Path = MODEL_PATH,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Train Logistic Regression & Multinomial Naive Bayes without data leakage, compare, and persist."""
    normalized_df = normalize_dataset_columns(df)
    if len(normalized_df) < 10:
        raise ValueError("Dataset must contain at least 10 valid labeled rows for training and evaluation.")

    class_counts = normalized_df["target"].value_counts()
    if len(class_counts) < 2 or int(class_counts.min()) < 2:
        raise ValueError("Dataset must contain at least 2 samples of both Spam and Legitimate classes.")

    cleaned_messages = batch_clean_texts(normalized_df["message"].tolist())
    X = pd.Series(cleaned_messages)
    y = normalized_df["target"]

    # Strict train/test split BEFORE any TF-IDF fitting to prevent data leakage
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y,
    )

    min_train_class = int(y_train.value_counts().min())
    n_splits = max(2, min(CV_FOLDS, min_train_class))
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_STATE)

    candidates = _build_candidate_models(len(X_train))
    comparison: dict[str, dict[str, Any]] = {}
    fitted_pipelines: dict[str, Pipeline] = {}

    for model_name, estimator in candidates.items():
        cv_pipeline = Pipeline(
            steps=[
                ("tfidf", build_tfidf_vectorizer(sample_count=len(X_train))),
                ("clf", estimator),
            ]
        )

        # Out-of-fold validation predictions on X_train only for unbiased model selection
        oof_probs = cross_val_predict(
            cv_pipeline,
            X_train,
            y_train,
            cv=cv,
            method="predict_proba",
        )[:, 1]
        oof_preds = (oof_probs >= 0.5).astype(int)
        selection_metrics = evaluate_model(y_train, oof_preds, oof_probs)

        # Fit fresh pipeline on full X_train and evaluate on held-out X_test
        final_pipeline = Pipeline(
            steps=[
                ("tfidf", build_tfidf_vectorizer(sample_count=len(X_train))),
                ("clf", _build_candidate_models(len(X_train))[model_name]),
            ]
        )
        final_pipeline.fit(X_train, y_train)
        test_probs = final_pipeline.predict_proba(X_test)[:, 1]
        test_preds = final_pipeline.predict(X_test)
        test_metrics = evaluate_model(y_test, test_preds, test_probs)

        fitted_pipelines[model_name] = final_pipeline
        comparison[model_name] = {
            "selection_metrics": selection_metrics,
            "test_metrics": test_metrics,
        }

    best_model_name = select_best_model(comparison)
    best_pipeline = fitted_pipelines[best_model_name]
    best_metrics = comparison[best_model_name]["test_metrics"]

    trained_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    metadata: dict[str, Any] = {
        "model_name": best_model_name,
        "trained_at": trained_at,
        "dataset_name": dataset_name,
        "dataset_source": dataset_source,
        "is_demo": bool(is_demo),
        "sample_count": int(len(normalized_df)),
        "train_count": int(len(X_train)),
        "test_count": int(len(X_test)),
        "cv_folds": int(n_splits),
        "spam_count_dataset": int((y == 1).sum()),
        "ham_count_dataset": int((y == 0).sum()),
        "vocabulary_size": int(len(best_pipeline.named_steps["tfidf"].vocabulary_)),
        "metrics": best_metrics,
        "comparison": {
            name: {
                "cv_validation": vals["selection_metrics"],
                "test": vals["test_metrics"],
            }
            for name, vals in comparison.items()
        },
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "pipeline": best_pipeline,
        "metadata": metadata,
    }
    joblib.dump(bundle, model_path)
    save_model_run(metadata, db_path=db_path)

    return metadata


def train_default_model(
    allow_download: bool = True,
    model_path: Path = MODEL_PATH,
    db_path: Path | str | None = None,
) -> dict[str, Any]:
    """Load the primary (or fallback) dataset and train/save the active model."""
    df, ds_info = load_training_dataset(allow_download=allow_download)
    return train_and_select_model(
        df=df,
        dataset_name=ds_info["dataset_name"],
        dataset_source=ds_info["dataset_source"],
        is_demo=ds_info["is_demo"],
        model_path=model_path,
        db_path=db_path,
    )


if __name__ == "__main__":
    result = train_default_model(allow_download=True)
    print(f"Trained best model: {result['model_name']}")
    print(f"Dataset: {result['dataset_name']} (demo={result['is_demo']}, samples={result['sample_count']})")
    print(f"Held-out Test Metrics: {result['metrics']}")
