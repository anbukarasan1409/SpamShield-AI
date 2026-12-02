"""Database package for SpamShield AI."""

from database.db_manager import (
    clear_detection_history,
    get_active_model_info,
    get_analytics_data,
    get_dashboard_stats,
    get_database_info,
    get_detection_history,
    get_model_history,
    init_db,
    log_bulk_detections,
    log_detection,
    save_model_run,
)

__all__ = [
    "init_db",
    "log_detection",
    "log_bulk_detections",
    "get_detection_history",
    "clear_detection_history",
    "save_model_run",
    "get_active_model_info",
    "get_model_history",
    "get_dashboard_stats",
    "get_analytics_data",
    "get_database_info",
]
