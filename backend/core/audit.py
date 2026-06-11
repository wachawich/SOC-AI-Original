import time
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from core.database import AsyncSessionLocal


class AuditLogger:
    """Write audit log entries to the audit_logs table."""

    @staticmethod
    async def log(
        event_type: str,
        actor_type: str,
        actor_id: Optional[str] = None,
        actor_label: Optional[str] = None,
        endpoint: Optional[str] = None,
        http_method: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        job_id: Optional[str] = None,
        prompt_snapshot: Optional[str] = None,
        ai_response_snapshot: Optional[str] = None,
        status_code: Optional[int] = None,
        duration_ms: Optional[int] = None,
        extra_data: Optional[dict] = None,
        db: Optional[AsyncSession] = None,
    ):
        from models.audit_log import AuditLog

        entry = AuditLog(
            event_type=event_type,
            actor_type=actor_type,
            actor_id=str(actor_id) if actor_id else None,
            actor_label=actor_label,
            endpoint=endpoint,
            http_method=http_method,
            ip_address=ip_address,
            user_agent=user_agent,
            job_id=job_id,
            prompt_snapshot=prompt_snapshot,
            ai_response_snapshot=ai_response_snapshot,
            status_code=status_code,
            duration_ms=duration_ms,
            extra_data=extra_data or {},
            timestamp=datetime.now(timezone.utc),
        )

        if db:
            db.add(entry)
            await db.flush()
        else:
            # Worker context — create own session
            async with AsyncSessionLocal() as session:
                session.add(entry)
                await session.commit()


audit_logger = AuditLogger()
