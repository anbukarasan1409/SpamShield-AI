"""Tables owned by the system module."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from spamshield.core.database import Base


class WorkerHeartbeat(Base):
    """When each background worker was last seen."""

    __tablename__ = "worker_heartbeats"

    worker_name: Mapped[str] = mapped_column(String(255), unique=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
