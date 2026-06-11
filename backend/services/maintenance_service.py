import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from models.ai_job import AIJob
from models.audit_log import AuditLog
from core.config import settings
from core.audit import audit_logger

logger = logging.getLogger(__name__)

async def cleanup_expired_data(db: AsyncSession):
    """
    Deletes analysis jobs and audit logs older than the configured retention period.
    """
    try:
        now = datetime.now(timezone.utc)
        
        # 1. Cleanup Jobs
        job_cutoff = now - timedelta(days=settings.RETENTION_DAYS_JOBS)
        job_stmt = delete(AIJob).where(AIJob.created_at < job_cutoff)
        job_result = await db.execute(job_stmt)
        
        # 2. Cleanup Audit Logs
        audit_cutoff = now - timedelta(days=settings.RETENTION_DAYS_AUDIT)
        audit_stmt = delete(AuditLog).where(AuditLog.timestamp < audit_cutoff)
        audit_result = await db.execute(audit_stmt)
        
        # Log to Audit Table
        await audit_logger.log(
            event_type="SYSTEM_CLEANUP",
            actor_type="system",
            actor_label="Maintenance Service",
            extra_data={
                "jobs_deleted": job_result.rowcount,
                "logs_deleted": audit_result.rowcount,
                "retention_jobs_days": settings.RETENTION_DAYS_JOBS,
                "retention_audit_days": settings.RETENTION_DAYS_AUDIT
            },
            db=db
        )
        
        await db.commit()
        
        logger.info(
            f"🧹 Maintenance: Cleaned up {job_result.rowcount} jobs and {audit_result.rowcount} audit logs. "
            f"(Retention: Jobs={settings.RETENTION_DAYS_JOBS}d, Audit={settings.RETENTION_DAYS_AUDIT}d)"
        )
        
    except Exception as e:
        await db.rollback()
        logger.error(f"❌ Maintenance Error: {e}")
