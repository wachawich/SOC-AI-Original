from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, String, Integer, DateTime, ForeignKey, Text, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
import enum

from core.database import Base


class EventType(str, enum.Enum):
    ANALYZE_REQUEST = "ANALYZE_REQUEST"
    JOB_QUEUED = "JOB_QUEUED"
    JOB_PROCESSING = "JOB_PROCESSING"
    JOB_COMPLETED = "JOB_COMPLETED"
    JOB_FAILED = "JOB_FAILED"
    AUTH_LOGIN = "AUTH_LOGIN"
    AUTH_FAILED = "AUTH_FAILED"
    AUTH_REFRESH = "AUTH_REFRESH"
    KEY_CREATED = "KEY_CREATED"
    KEY_REVOKED = "KEY_REVOKED"
    USER_CREATED = "USER_CREATED"
    USER_UPDATED = "USER_UPDATED"
    USER_DELETED = "USER_DELETED"
    AUDIT_EXPORTED = "AUDIT_EXPORTED"
    SYSTEM_CLEANUP = "SYSTEM_CLEANUP"


class ActorType(str, enum.Enum):
    USER = "user"
    API_KEY = "api_key"
    SYSTEM = "system"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_type: Mapped[EventType] = mapped_column(SAEnum(EventType), nullable=False, index=True)
    actor_type: Mapped[ActorType] = mapped_column(SAEnum(ActorType), nullable=False)
    actor_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    actor_label: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)  # username or key prefix

    endpoint: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    http_method: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    job_id: Mapped[Optional[str]] = mapped_column(
        UUID(as_uuid=False), ForeignKey("ai_jobs.job_id", ondelete="SET NULL"), nullable=True, index=True
    )
    prompt_snapshot: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_response_snapshot: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True, default=dict)

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )

    def __repr__(self):
        return f"<AuditLog {self.event_type} by {self.actor_label} @ {self.timestamp}>"
