import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from core.database import get_db
from core.deps import get_current_user, require_role
from core.security import hash_password, generate_api_key
from core.audit import audit_logger
from models.user import User, Role
from models.api_key import APIKey
from models.audit_log import AuditLog
from schemas.admin import (
    CreateUserRequest, UpdateUserRequest, UserResponse,
    CreateAPIKeyRequest, APIKeyCreatedResponse, APIKeyResponse,
    AdminStatsResponse,
)
from schemas.audit import AuditLogResponse, AuditLogListResponse

router = APIRouter(prefix="/admin", tags=["Admin"])


# ── Users ─────────────────────────────────────────────────────────────────────

@router.get("/users", response_model=list[UserResponse])
async def list_users(
    user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).options(selectinload(User.role)))
    users = result.scalars().all()
    return [UserResponse(id=u.id, username=u.username, email=u.email,
                         role=u.role.name, is_active=u.is_active, created_at=u.created_at)
            for u in users]


@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(
    body: CreateUserRequest,
    current_user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    # Check duplicate
    exists = (await db.execute(select(User).where(User.username == body.username))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Username already exists")

    role_result = await db.execute(select(Role).where(Role.name == body.role))
    role = role_result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=400, detail=f"Role '{body.role}' not found")

    new_user = User(
        username=body.username,
        email=body.email,
        hashed_password=hash_password(body.password),
        role_id=role.id,
    )
    db.add(new_user)
    await db.flush()
    await audit_logger.log(
        event_type="USER_CREATED",
        actor_type="user",
        actor_id=str(current_user.id),
        actor_label=current_user.username,
        extra_data={"new_user": body.username, "role": body.role},
        db=db,
    )
    await db.commit()
    await db.refresh(new_user)
    return UserResponse(id=new_user.id, username=new_user.username, email=new_user.email,
                        role=role.name, is_active=new_user.is_active, created_at=new_user.created_at)


@router.put("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    body: UpdateUserRequest,
    current_user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).options(selectinload(User.role)).where(User.id == user_id)
    )
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    if body.password:
        target.hashed_password = hash_password(body.password)
    if body.email:
        target.email = body.email
    if body.is_active is not None:
        target.is_active = body.is_active
    if body.role:
        role_result = await db.execute(select(Role).where(Role.name == body.role))
        role = role_result.scalar_one_or_none()
        if not role:
            raise HTTPException(status_code=400, detail=f"Role '{body.role}' not found")
        target.role_id = role.id

    # Audit logging for updates
    changes = []
    if body.password: changes.append("password")
    if body.email: changes.append("email")
    if body.role: changes.append("role")
    if body.is_active is not None: changes.append("is_active")

    await audit_logger.log(
        event_type="USER_UPDATED",
        actor_type="user",
        actor_id=str(current_user.id),
        actor_label=current_user.username,
        extra_data={"target_user": target.username, "changes": changes},
        db=db,
    )
    await db.commit()
    await db.refresh(target)
    return UserResponse(id=target.id, username=target.username, email=target.email,
                        role=target.role.name, is_active=target.is_active, created_at=target.created_at)


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(
    user_id: str,
    current_user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    if user_id == str(current_user.id):
        raise HTTPException(status_code=400, detail="Cannot delete yourself")

    result = await db.execute(select(User).where(User.id == user_id))
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    await db.delete(target)
    await audit_logger.log(
        event_type="USER_DELETED",
        actor_type="user",
        actor_id=str(current_user.id),
        actor_label=current_user.username,
        extra_data={"deleted_user": target.username},
        db=db,
    )
    await db.commit()


# ── API Keys ──────────────────────────────────────────────────────────────────

@router.get("/api-keys", response_model=list[APIKeyResponse])
async def list_api_keys(
    current_user=Depends(require_role("admin", "analyst")),
    db: AsyncSession = Depends(get_db),
):
    query = select(APIKey).options(selectinload(APIKey.owner))
    if current_user.role.name != "admin":
        query = query.where(APIKey.owner_id == current_user.id)
    result = await db.execute(query)
    keys = result.scalars().all()
    return [
        APIKeyResponse(
            id=k.id, name=k.name, key_prefix=k.key_prefix,
            owner_username=k.owner.username, is_active=k.is_active,
            expires_at=k.expires_at, last_used_at=k.last_used_at, created_at=k.created_at,
        )
        for k in keys
    ]


@router.post("/api-keys", response_model=APIKeyCreatedResponse, status_code=201)
async def create_api_key(
    body: CreateAPIKeyRequest,
    current_user=Depends(require_role("admin", "analyst")),
    db: AsyncSession = Depends(get_db),
):
    full_key, prefix, hashed = generate_api_key()
    expires_at = None
    if body.expires_days:
        expires_at = datetime.now(timezone.utc) + timedelta(days=body.expires_days)

    key_record = APIKey(
        name=body.name,
        key_prefix=prefix,
        hashed_key=hashed,
        owner_id=current_user.id,
        expires_at=expires_at,
    )
    db.add(key_record)
    await db.flush()
    await audit_logger.log(
        event_type="KEY_CREATED",
        actor_type="user",
        actor_id=str(current_user.id),
        actor_label=current_user.username,
        extra_data={"key_name": body.name, "prefix": prefix},
        db=db,
    )
    await db.commit()
    return APIKeyCreatedResponse(
        id=str(key_record.id), name=key_record.name,
        key=full_key, key_prefix=prefix,
        expires_at=expires_at, created_at=key_record.created_at,
    )


@router.delete("/api-keys/{key_id}", status_code=204)
async def revoke_api_key(
    key_id: str,
    current_user=Depends(require_role("admin", "analyst")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(APIKey).where(APIKey.id == key_id))
    key_record = result.scalar_one_or_none()
    if not key_record:
        raise HTTPException(status_code=404, detail="API Key not found")
    if current_user.role.name != "admin" and key_record.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your key")

    key_record.is_active = False
    await audit_logger.log(
        event_type="KEY_REVOKED",
        actor_type="user",
        actor_id=str(current_user.id),
        actor_label=current_user.username,
        extra_data={"key_id": key_id, "key_prefix": key_record.key_prefix},
        db=db,
    )
    await db.commit()


# ── Audit Logs ────────────────────────────────────────────────────────────────

@router.get("/audit-logs", response_model=AuditLogListResponse)
async def list_audit_logs(
    skip: int = 0,
    limit: int = 100,
    event_type: Optional[str] = None,
    actor_label: Optional[str] = None,
    ip_address: Optional[str] = None,
    status_code: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    current_user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    query = select(AuditLog).order_by(AuditLog.timestamp.desc())
    count_q = select(func.count()).select_from(AuditLog)

    filters = []
    if event_type:
        filters.append(AuditLog.event_type == event_type)
    if actor_label:
        filters.append(AuditLog.actor_label.ilike(f"%{actor_label}%"))
    if ip_address:
        filters.append(AuditLog.ip_address.ilike(f"%{ip_address}%"))
    if status_code:
        filters.append(AuditLog.status_code == status_code)
    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)
            filters.append(AuditLog.timestamp >= dt_from)
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to).replace(tzinfo=timezone.utc)
            filters.append(AuditLog.timestamp <= dt_to)
        except ValueError:
            pass

    for f in filters:
        query = query.where(f)
        count_q = count_q.where(f)

    total = (await db.execute(count_q)).scalar()
    logs = (await db.execute(query.offset(skip).limit(limit))).scalars().all()
    return AuditLogListResponse(total=total, items=list(logs))


@router.get("/audit-logs/export")
async def export_audit_logs(
    current_user=Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(10000))
    logs = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "timestamp", "event_type", "actor_type", "actor_label",
                     "endpoint", "http_method", "ip_address", "job_id",
                     "status_code", "duration_ms"])
    for log in logs:
        writer.writerow([log.id, log.timestamp, log.event_type, log.actor_type,
                         log.actor_label, log.endpoint, log.http_method, log.ip_address,
                         log.job_id, log.status_code, log.duration_ms])

    await audit_logger.log(
        event_type="AUDIT_EXPORTED",
        actor_type="user",
        actor_id=str(current_user.id),
        actor_label=current_user.username,
        extra_data={"records_count": len(logs)},
        db=db,
    )
    await db.commit()
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=audit_logs.csv"},
    )


@router.get("/stats", response_model=AdminStatsResponse)
async def stats(
    current_user=Depends(require_role("admin", "analyst", "readonly")),
    db: AsyncSession = Depends(get_db),
):
    from models.ai_job import AIJob, JobStatus
    from sqlalchemy import case

    total = (await db.execute(select(func.count()).select_from(AIJob))).scalar()
    pending = (await db.execute(
        select(func.count()).select_from(AIJob).where(AIJob.status == JobStatus.PENDING)
    )).scalar()
    processing = (await db.execute(
        select(func.count()).select_from(AIJob).where(AIJob.status == JobStatus.PROCESSING)
    )).scalar()
    completed = (await db.execute(
        select(func.count()).select_from(AIJob).where(AIJob.status == JobStatus.COMPLETED)
    )).scalar()
    failed = (await db.execute(
        select(func.count()).select_from(AIJob).where(AIJob.status == JobStatus.FAILED)
    )).scalar()

    avg_ms = (await db.execute(
        select(func.avg(AIJob.processing_time_ms)).where(AIJob.status == JobStatus.COMPLETED)
    )).scalar()

    # Token stats
    token_sums = (await db.execute(
        select(
            func.sum(AIJob.tokens_prompt),
            func.sum(AIJob.tokens_eval)
        ).where(AIJob.status == JobStatus.COMPLETED)
    )).one_or_none()
    
    total_tokens = 0
    if token_sums:
        total_tokens = (token_sums[0] or 0) + (token_sums[1] or 0)
    
    avg_tokens = 0
    if completed > 0:
        avg_tokens = int(total_tokens / completed)

    return AdminStatsResponse(
        total_jobs=total,
        pending=pending,
        processing=processing,
        completed=completed,
        failed=failed,
        avg_processing_ms=int(avg_ms) if avg_ms else 0,
        total_tokens=total_tokens,
        avg_tokens=avg_tokens,
        model=__import__("core.config", fromlist=["settings"]).settings.OLLAMA_MODEL,
    )
