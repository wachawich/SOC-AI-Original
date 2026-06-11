"""
AI Worker — analyze_alert job

Flow:
  1. Update job status → PROCESSING
  2. Build rendered_prompt = prompt + raw_log  (Option B)
  3. Call Ollama /api/generate
  4. Save ai_response to DB
  5. Update job status → COMPLETED / FAILED
  6. Write AuditLog entries
"""
import time
import logging
from datetime import datetime, timezone

from sqlalchemy import select, update

from core.database import AsyncSessionLocal
from core.audit import audit_logger
from models.ai_job import AIJob, JobStatus
from services.ollama_service import ollama_service
from services.maintenance_service import cleanup_expired_data

logger = logging.getLogger(__name__)


async def analyze_alert(
    ctx,
    *,
    job_id: str,
    alert_id: str,
    alert_name: str,
    raw_log: str,
    prompt: str,
    api_key_id: str | None = None,
    actor_label: str | None = None,
    ip_address: str | None = None,
):
    """ARQ job handler — called by soc-worker container."""
    start_time = time.time()

    async with AsyncSessionLocal() as db:
        # ── 1. Fetch job record ───────────────────────────────────────────────
        result = await db.execute(select(AIJob).where(AIJob.job_id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            return  # Job was deleted or never persisted

        # ── 2. Mark as PROCESSING ─────────────────────────────────────────────
        job.status = JobStatus.PROCESSING
        await db.commit()

        await audit_logger.log(
            event_type="JOB_PROCESSING",
            actor_type="system",
            actor_label=actor_label,
            job_id=job_id,
            extra_data={"alert_id": alert_id, "alert_name": alert_name},
        )

        # ── 3. Build rendered prompt (Option B) ───────────────────────────────
        rendered = ollama_service.build_rendered_prompt(prompt, raw_log)
        job.rendered_prompt = rendered
        await db.commit()

        # ── 4. Call Ollama ─────────────────────────────────────────────────────
        try:
            ollama_result = await ollama_service.generate(rendered)
            ai_response = ollama_result["response"]
            model_used = ollama_result["model"]
            ollama_ms = ollama_result["total_duration_ms"]
            tokens_prompt = ollama_result["tokens_prompt"]
            tokens_eval = ollama_result["tokens_eval"]
        except Exception as e:
            logger.error(f"❌ Critical Worker Error for Job {job_id}: {e}")
            # Mark as failed in DB if session is still alive
            try:
                stmt = update(AIJob).where(AIJob.job_id == job_id).values(
                    status=JobStatus.FAILED,
                    error_message=str(e),
                    completed_at=datetime.now(timezone.utc)
                )
                await db.execute(stmt)
                await db.commit()
            except: pass

            await audit_logger.log(
                event_type="JOB_FAILED",
                actor_type="system",
                actor_label=actor_label,
                job_id=job_id,
                prompt_snapshot=rendered,
                extra_data={"error": str(e), "alert_id": alert_id},
            )
            return

        # ── 5. Save result ─────────────────────────────────────────────────────
        elapsed_ms = int((time.time() - start_time) * 1000)
        job.status = JobStatus.COMPLETED
        job.ai_response = ai_response
        job.model_used = model_used
        job.processing_time_ms = elapsed_ms
        job.tokens_prompt = tokens_prompt
        job.tokens_eval = tokens_eval
        job.completed_at = datetime.now(timezone.utc)
        await db.commit()

        # ── 6. Audit log ───────────────────────────────────────────────────────
        await audit_logger.log(
            event_type="JOB_COMPLETED",
            actor_type="api_key" if api_key_id else "system",
            actor_id=api_key_id,
            actor_label=actor_label,
            job_id=job_id,
            prompt_snapshot=rendered,
            ai_response_snapshot=ai_response,
            ip_address=ip_address,
            duration_ms=elapsed_ms,
            extra_data={
                "alert_id": alert_id,
                "alert_name": alert_name,
                "model": model_used,
                "ollama_ms": ollama_ms,
            },
        )

async def run_maintenance(ctx):
    """ARQ cron job handler — runs cleanup."""
    async with AsyncSessionLocal() as db:
        await cleanup_expired_data(db)
