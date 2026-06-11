from typing import Optional
from fastapi import Depends, HTTPException, Security, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.security import decode_token, verify_api_key
from core.audit import audit_logger

bearer_scheme = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    from models.user import User

    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not credentials:
        raise exc
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise exc
        user_id: str = payload.get("sub")
        if not user_id:
            raise exc
    except JWTError:
        raise exc

    from sqlalchemy.orm import selectinload

    result = await db.execute(
        select(User).where(User.id == user_id).options(selectinload(User.role))
    )
    user = result.scalar_one_or_none()
    if not user or not user.is_active:
        raise exc
    return user


async def get_current_active_user(user=Depends(get_current_user)):
    return user


def require_role(*roles: str):
    async def checker(user=Depends(get_current_user)):
        if user.role.name not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {list(roles)}",
            )
        return user
    return checker


async def get_api_key_record(
    request: Request,
    api_key: Optional[str] = Security(api_key_header),
    db: AsyncSession = Depends(get_db),
):
    from models.api_key import APIKey
    from datetime import datetime, timezone

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key header required",
        )

    prefix = api_key[:11]
    result = await db.execute(
        select(APIKey).where(APIKey.key_prefix == prefix, APIKey.is_active == True)
    )
    key_record = result.scalar_one_or_none()

    if not key_record or not verify_api_key(api_key, key_record.hashed_key):
        await audit_logger.log(
            event_type="AUTH_KEY_FAILED",
            actor_type="api_key",
            actor_label=prefix if api_key else "None",
            endpoint=request.url.path,
            http_method=request.method,
            ip_address=request.client.host if request.client else None,
            status_code=401,
            extra_data={"reason": "Invalid or missing key"},
            db=db,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API Key",
        )
    if key_record.expires_at and key_record.expires_at < datetime.now(timezone.utc):
        await audit_logger.log(
            event_type="AUTH_KEY_FAILED",
            actor_type="api_key",
            actor_id=str(key_record.id),
            actor_label=key_record.key_prefix,
            endpoint=request.url.path,
            http_method=request.method,
            ip_address=request.client.host if request.client else None,
            status_code=401,
            extra_data={"reason": "Key expired"},
            db=db,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key expired",
        )

    # Update last_used
    key_record.last_used_at = datetime.now(timezone.utc)
    await db.commit()
    return key_record
