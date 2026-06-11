from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from core.database import get_db
from core.deps import get_api_key_record, get_current_user
from core.audit import audit_logger
from models.ai_job import AIJob, JobStatus
from schemas.analysis import AnalyzeRequest, JobQueuedResponse, JobStatusResponse, JobListResponse
from workers.queue import get_arq_pool

router = APIRouter(prefix="/v1", tags=["Analysis"])


@router.post("/analyze", response_model=JobQueuedResponse)
async def analyze(
    body: AnalyzeRequest,
    request: Request,
    api_key=Depends(get_api_key_record),
    db: AsyncSession = Depends(get_db),
):
    """Receive alert from SOAR, create job, enqueue for Ollama processing."""

    # Create job record
    job = AIJob(
        alert_id=body.alert_id,
        alert_name=body.alert_name,
        raw_log=body.raw_log,
        prompt=body.prompt,
        api_key_id=api_key.id,
        owner_id=api_key.owner_id,
        status=JobStatus.PENDING,
    )
    db.add(job)
    await db.flush()  # get job.id before commit
    job_id = str(job.job_id)

    # Audit: request received
    await audit_logger.log(
        event_type="ANALYZE_REQUEST",
        actor_type="api_key",
        actor_id=str(api_key.id),
        actor_label=api_key.key_prefix,
        endpoint="/v1/analyze",
        http_method="POST",
        ip_address=request.client.host if request.client else None,
        job_id=job_id,
        prompt_snapshot=body.prompt,
        status_code=202,
        extra_data={"alert_id": body.alert_id, "alert_name": body.alert_name},
        db=db,
    )
    await db.commit()

    # Enqueue job to Redis/ARQ
    pool = await get_arq_pool()
    await pool.enqueue_job(
        "analyze_alert",
        job_id=job_id,
        alert_id=body.alert_id,
        alert_name=body.alert_name,
        raw_log=body.raw_log,
        prompt=body.prompt,
        api_key_id=str(api_key.id),
        actor_label=api_key.key_prefix,
        ip_address=request.client.host if request.client else None,
        _job_id=job_id,  # use same ID in ARQ for idempotency
    )
    await pool.aclose()

    # Audit: queued
    await audit_logger.log(
        event_type="JOB_QUEUED",
        actor_type="system",
        job_id=job_id,
        extra_data={"alert_id": body.alert_id},
    )

    return JobQueuedResponse(job_id=job_id)


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job(
    job_id: str,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(AIJob).where(AIJob.job_id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/results", response_model=JobListResponse)
async def list_results(
    skip: int = 0,
    limit: int = 50,
    status_filter: str | None = None,
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy.orm import selectinload

    query = select(AIJob).options(selectinload(AIJob.owner), selectinload(AIJob.api_key))
    if status_filter:
        query = query.where(AIJob.status == status_filter)
    query = query.order_by(AIJob.created_at.desc()).offset(skip).limit(limit)

    count_q = select(func.count()).select_from(AIJob)
    if status_filter:
        count_q = count_q.where(AIJob.status == status_filter)

    total = (await db.execute(count_q)).scalar()
    jobs = (await db.execute(query)).scalars().all()

    # Manual mapping to ensure job_id is correctly picked up
    items = []
    for j in jobs:
        items.append({
            "job_id": j.job_id,
            "alert_id": j.alert_id,
            "alert_name": j.alert_name,
            "raw_log": j.raw_log,
            "prompt": j.prompt,
            "status": j.status,
            "ai_response": j.ai_response,
            "error_message": j.error_message,
            "model_used": j.model_used,
            "processing_time_ms": j.processing_time_ms,
            "tokens_prompt": j.tokens_prompt,
            "tokens_eval": j.tokens_eval,
            "created_at": j.created_at,
            "completed_at": j.completed_at
        })

    return JobListResponse(total=total, items=items)


@router.get("/results/{job_id}", response_model=JobStatusResponse)
async def get_job_result(
    job_id: str,
    api_key=Depends(get_api_key_record),
    db: AsyncSession = Depends(get_db),
):
    """Allow SOAR to poll for results using API Key."""
    result = await db.execute(select(AIJob).where(AIJob.job_id == job_id))
    job = result.scalar_one_or_none()
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    return job
