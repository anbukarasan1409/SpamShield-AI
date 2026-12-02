"""SQLite persistence layer for SpamShield AI."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from config import DB_PATH


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _utc_today() -> str:
    """Return current UTC date in YYYY-MM-DD format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


@contextmanager
def get_connection(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection and ensure clean commit/close."""
    target_path = Path(db_path) if db_path is not None else DB_PATH
    target_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str | None = None) -> None:
    """Initialize required SQLite tables and indexes if they do not exist."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS detection_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                channel TEXT NOT NULL,
                message_text TEXT NOT NULL,
                cleaned_text TEXT NOT NULL,
                prediction TEXT NOT NULL,
                spam_probability REAL NOT NULL,
                confidence_score REAL NOT NULL,
                risk_level TEXT NOT NULL,
                model_name TEXT NOT NULL,
                heuristic_score REAL NOT NULL DEFAULT 0.0,
                urls_found TEXT NOT NULL DEFAULT '[]',
                suspicious_keywords TEXT NOT NULL DEFAULT '[]',
                explanation_summary TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'single'
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_detection_created_at
            ON detection_history (created_at DESC);
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_detection_prediction
            ON detection_history (prediction);
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS model_registry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trained_at TEXT NOT NULL,
                model_name TEXT NOT NULL,
                dataset_name TEXT NOT NULL,
                dataset_source TEXT NOT NULL,
                is_demo INTEGER NOT NULL DEFAULT 0,
                sample_count INTEGER NOT NULL,
                train_count INTEGER NOT NULL,
                test_count INTEGER NOT NULL,
                accuracy REAL NOT NULL,
                precision_score REAL NOT NULL,
                recall_score REAL NOT NULL,
                f1_score REAL NOT NULL,
                confusion_matrix TEXT NOT NULL,
                classification_report TEXT NOT NULL,
                comparison_metrics TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_stats (
                stat_date TEXT PRIMARY KEY,
                total_scans INTEGER NOT NULL DEFAULT 0,
                spam_count INTEGER NOT NULL DEFAULT 0,
                legit_count INTEGER NOT NULL DEFAULT 0,
                cumulative_spam_prob REAL NOT NULL DEFAULT 0.0,
                updated_at TEXT NOT NULL
            );
            """
        )


def _update_daily_stats(
    conn: sqlite3.Connection,
    stat_date: str,
    total_delta: int,
    spam_delta: int,
    legit_delta: int,
    prob_sum_delta: float,
) -> None:
    """Upsert daily aggregate counters in analysis_stats."""
    now_iso = _utc_now_iso()
    conn.execute(
        """
        INSERT INTO analysis_stats (
            stat_date, total_scans, spam_count, legit_count, cumulative_spam_prob, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(stat_date) DO UPDATE SET
            total_scans = total_scans + excluded.total_scans,
            spam_count = spam_count + excluded.spam_count,
            legit_count = legit_count + excluded.legit_count,
            cumulative_spam_prob = cumulative_spam_prob + excluded.cumulative_spam_prob,
            updated_at = excluded.updated_at;
        """,
        (stat_date, total_delta, spam_delta, legit_delta, prob_sum_delta, now_iso),
    )


def log_detection(
    result: dict[str, Any],
    source: str = "single",
    db_path: Path | str | None = None,
) -> int:
    """Persist a single detection result and update daily statistics."""
    init_db(db_path)
    created_at = _utc_now_iso()
    stat_date = created_at[:10]

    prediction = str(result["prediction"])
    spam_prob = float(result["spam_probability"])
    confidence = float(result["confidence_score"])
    is_spam = prediction.lower() == "spam"

    urls_json = json.dumps(result.get("security_indicators", {}).get("urls_found", []))
    keywords_json = json.dumps(
        result.get("security_indicators", {}).get("all_flagged_keywords", [])
    )

    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO detection_history (
                created_at, channel, message_text, cleaned_text, prediction,
                spam_probability, confidence_score, risk_level, model_name,
                heuristic_score, urls_found, suspicious_keywords,
                explanation_summary, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                created_at,
                str(result.get("channel", "SMS")),
                str(result.get("raw_text", "")),
                str(result.get("cleaned_text", "")),
                prediction,
                spam_prob,
                confidence,
                str(result.get("risk_level", "Low")),
                str(result.get("model_name", "Unknown")),
                float(result.get("security_indicators", {}).get("heuristic_score", 0.0)),
                urls_json,
                keywords_json,
                str(result.get("explanation", {}).get("summary", "")),
                source,
            ),
        )
        _update_daily_stats(
            conn,
            stat_date=stat_date,
            total_delta=1,
            spam_delta=1 if is_spam else 0,
            legit_delta=0 if is_spam else 1,
            prob_sum_delta=spam_prob,
        )
        return int(cursor.lastrowid)


def log_bulk_detections(
    results: list[dict[str, Any]],
    source: str = "bulk",
    db_path: Path | str | None = None,
) -> int:
    """Persist multiple detection results efficiently in a single transaction."""
    if not results:
        return 0
    init_db(db_path)
    created_at = _utc_now_iso()
    stat_date = created_at[:10]

    rows: list[tuple[Any, ...]] = []
    spam_count = 0
    legit_count = 0
    prob_sum = 0.0

    for item in results:
        prediction = str(item["prediction"])
        spam_prob = float(item["spam_probability"])
        is_spam = prediction.lower() == "spam"
        spam_count += 1 if is_spam else 0
        legit_count += 0 if is_spam else 1
        prob_sum += spam_prob

        sec = item.get("security_indicators", {})
        rows.append(
            (
                created_at,
                str(item.get("channel", "SMS")),
                str(item.get("raw_text", "")),
                str(item.get("cleaned_text", "")),
                prediction,
                spam_prob,
                float(item["confidence_score"]),
                str(item.get("risk_level", "Low")),
                str(item.get("model_name", "Unknown")),
                float(sec.get("heuristic_score", 0.0)),
                json.dumps(sec.get("urls_found", [])),
                json.dumps(sec.get("all_flagged_keywords", [])),
                str(item.get("explanation", {}).get("summary", "")),
                source,
            )
        )

    with get_connection(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO detection_history (
                created_at, channel, message_text, cleaned_text, prediction,
                spam_probability, confidence_score, risk_level, model_name,
                heuristic_score, urls_found, suspicious_keywords,
                explanation_summary, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            rows,
        )
        _update_daily_stats(
            conn,
            stat_date=stat_date,
            total_delta=len(rows),
            spam_delta=spam_count,
            legit_delta=legit_count,
            prob_sum_delta=prob_sum,
        )
    return len(rows)


def _deserialize_detection_row(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a SQLite Row from detection_history into a Python dictionary."""
    data = dict(row)
    for key in ("urls_found", "suspicious_keywords"):
        try:
            data[key] = json.loads(data.get(key) or "[]")
        except json.JSONDecodeError:
            data[key] = []
    return data


def get_detection_history(
    limit: int = 200,
    prediction: str | None = None,
    channel: str | None = None,
    search_query: str | None = None,
    min_confidence: float | None = None,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Query detection history with optional prediction, channel, and text filters."""
    init_db(db_path)
    clauses: list[str] = []
    params: list[Any] = []

    if prediction and prediction != "All":
        clauses.append("prediction = ?")
        params.append(prediction)
    if channel and channel != "All":
        clauses.append("channel = ?")
        params.append(channel)
    if search_query and search_query.strip():
        clauses.append("(message_text LIKE ? OR suspicious_keywords LIKE ?)")
        pattern = f"%{search_query.strip()}%"
        params.extend([pattern, pattern])
    if min_confidence is not None and min_confidence > 0:
        clauses.append("confidence_score >= ?")
        params.append(float(min_confidence))

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(int(limit))

    query = f"""
        SELECT *
        FROM detection_history
        {where_sql}
        ORDER BY id DESC
        LIMIT ?;
    """
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_deserialize_detection_row(row) for row in rows]


def clear_detection_history(db_path: Path | str | None = None) -> int:
    """Delete all rows from detection_history and analysis_stats. Returns removed row count."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        count_row = conn.execute("SELECT COUNT(*) AS cnt FROM detection_history;").fetchone()
        removed = int(count_row["cnt"]) if count_row else 0
        conn.execute("DELETE FROM detection_history;")
        conn.execute("DELETE FROM analysis_stats;")
    return removed


def save_model_run(
    model_metadata: dict[str, Any],
    db_path: Path | str | None = None,
) -> int:
    """Record a trained model evaluation run and mark it as active."""
    init_db(db_path)
    metrics = model_metadata["metrics"]
    with get_connection(db_path) as conn:
        conn.execute("UPDATE model_registry SET is_active = 0 WHERE is_active = 1;")
        cursor = conn.execute(
            """
            INSERT INTO model_registry (
                trained_at, model_name, dataset_name, dataset_source, is_demo,
                sample_count, train_count, test_count,
                accuracy, precision_score, recall_score, f1_score,
                confusion_matrix, classification_report, comparison_metrics, is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1);
            """,
            (
                str(model_metadata.get("trained_at", _utc_now_iso())),
                str(model_metadata["model_name"]),
                str(model_metadata.get("dataset_name", "Unknown")),
                str(model_metadata.get("dataset_source", "Unknown")),
                1 if model_metadata.get("is_demo", False) else 0,
                int(model_metadata.get("sample_count", 0)),
                int(model_metadata.get("train_count", 0)),
                int(model_metadata.get("test_count", 0)),
                float(metrics["accuracy"]),
                float(metrics["precision"]),
                float(metrics["recall"]),
                float(metrics["f1_score"]),
                json.dumps(metrics["confusion_matrix"]),
                json.dumps(metrics["classification_report"]),
                json.dumps(model_metadata.get("comparison", {})),
            ),
        )
        return int(cursor.lastrowid)


def _deserialize_model_row(row: sqlite3.Row) -> dict[str, Any]:
    """Deserialize JSON columns on a model_registry row."""
    data = dict(row)
    data["is_demo"] = bool(data.get("is_demo", 0))
    data["is_active"] = bool(data.get("is_active", 0))
    for key in ("confusion_matrix", "classification_report", "comparison_metrics"):
        try:
            data[key] = json.loads(data.get(key) or "{}")
        except json.JSONDecodeError:
            data[key] = {}
    return data


def get_active_model_info(db_path: Path | str | None = None) -> dict[str, Any] | None:
    """Return metadata for the active model in model_registry, if any."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM model_registry WHERE is_active = 1 ORDER BY id DESC LIMIT 1;"
        ).fetchone()
    return _deserialize_model_row(row) if row else None


def get_model_history(limit: int = 20, db_path: Path | str | None = None) -> list[dict[str, Any]]:
    """Return recent model training runs."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM model_registry ORDER BY id DESC LIMIT ?;",
            (int(limit),),
        ).fetchall()
    return [_deserialize_model_row(row) for row in rows]


def get_dashboard_stats(db_path: Path | str | None = None) -> dict[str, Any]:
    """Compute real-time aggregate metrics for the dashboard and API /stats."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_analyzed,
                COALESCE(SUM(CASE WHEN prediction = 'Spam' THEN 1 ELSE 0 END), 0) AS spam_detected,
                COALESCE(SUM(CASE WHEN prediction = 'Legitimate' THEN 1 ELSE 0 END), 0) AS legitimate_messages,
                COALESCE(AVG(spam_probability), 0.0) AS avg_spam_probability,
                COALESCE(AVG(confidence_score), 0.0) AS avg_confidence
            FROM detection_history;
            """
        ).fetchone()

    total = int(agg["total_analyzed"]) if agg else 0
    spam_count = int(agg["spam_detected"]) if agg else 0
    legit_count = int(agg["legitimate_messages"]) if agg else 0
    spam_rate = (spam_count / total * 100.0) if total > 0 else 0.0

    return {
        "total_analyzed": total,
        "spam_detected": spam_count,
        "legitimate_messages": legit_count,
        "spam_percentage": round(spam_rate, 2),
        "avg_spam_probability": round(float(agg["avg_spam_probability"]) * 100.0, 2) if agg else 0.0,
        "avg_confidence": round(float(agg["avg_confidence"]) * 100.0, 2) if agg else 0.0,
    }


def get_analytics_data(db_path: Path | str | None = None) -> dict[str, Any]:
    """Return structured time-series, channel, risk, and keyword analytics from SQLite."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        daily_rows = conn.execute(
            """
            SELECT stat_date, total_scans, spam_count, legit_count,
                   CASE WHEN total_scans > 0 THEN cumulative_spam_prob / total_scans ELSE 0.0 END AS avg_prob
            FROM analysis_stats
            ORDER BY stat_date ASC;
            """
        ).fetchall()

        channel_rows = conn.execute(
            """
            SELECT channel, prediction, COUNT(*) AS count
            FROM detection_history
            GROUP BY channel, prediction;
            """
        ).fetchall()

        risk_rows = conn.execute(
            """
            SELECT risk_level, COUNT(*) AS count
            FROM detection_history
            GROUP BY risk_level;
            """
        ).fetchall()

        keyword_rows = conn.execute(
            """
            SELECT suspicious_keywords
            FROM detection_history
            WHERE suspicious_keywords != '[]';
            """
        ).fetchall()

        prob_rows = conn.execute(
            """
            SELECT spam_probability, prediction
            FROM detection_history
            ORDER BY id DESC
            LIMIT 500;
            """
        ).fetchall()

    keyword_counter: Counter[str] = Counter()
    for row in keyword_rows:
        try:
            words = json.loads(row["suspicious_keywords"] or "[]")
            for w in words:
                keyword_counter[str(w).lower()] += 1
        except json.JSONDecodeError:
            continue

    return {
        "daily_stats": [dict(r) for r in daily_rows],
        "channel_breakdown": [dict(r) for r in channel_rows],
        "risk_breakdown": [dict(r) for r in risk_rows],
        "top_keywords": [
            {"keyword": kw, "count": cnt} for kw, cnt in keyword_counter.most_common(15)
        ],
        "probability_samples": [dict(r) for r in prob_rows],
    }


def get_database_info(db_path: Path | str | None = None) -> dict[str, Any]:
    """Return SQLite file location, size, and table row counts."""
    target_path = Path(db_path) if db_path is not None else DB_PATH
    init_db(target_path)
    with get_connection(target_path) as conn:
        history_count = conn.execute("SELECT COUNT(*) AS c FROM detection_history;").fetchone()["c"]
        model_count = conn.execute("SELECT COUNT(*) AS c FROM model_registry;").fetchone()["c"]
        stats_count = conn.execute("SELECT COUNT(*) AS c FROM analysis_stats;").fetchone()["c"]

    size_bytes = target_path.stat().st_size if target_path.exists() else 0
    return {
        "db_path": str(target_path),
        "exists": target_path.exists(),
        "size_kb": round(size_bytes / 1024.0, 2),
        "detection_history_rows": int(history_count),
        "model_registry_rows": int(model_count),
        "analysis_stats_rows": int(stats_count),
        "last_checked": _utc_today(),
    }
