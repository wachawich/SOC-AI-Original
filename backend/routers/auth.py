from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.deps import get_current_user
from core.audit import audit_logger
from schemas.auth import LoginRequest, TokenResponse, RefreshRequest, UserMeResponse
from services.auth_service import authenticate_user, issue_tokens, refresh_access_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await authenticate_user(db, body.username, body.password)
    if not user:
        await audit_logger.log(
            event_type="AUTH_FAILED",
            actor_type="user",
            actor_label=body.username,
            endpoint="/auth/login",
            http_method="POST",
            ip_address=request.client.host if request.client else None,
            status_code=401,
            db=db,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    tokens = issue_tokens(user)
    await audit_logger.log(
        event_type="AUTH_LOGIN",
        actor_type="user",
        actor_id=str(user.id),
        actor_label=user.username,
        endpoint="/auth/login",
        http_method="POST",
        ip_address=request.client.host if request.client else None,
        status_code=200,
        db=db,
    )
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    tokens = await refresh_access_token(db, body.refresh_token)
    if not tokens:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    return tokens


@router.get("/me", response_model=UserMeResponse)
async def me(user=Depends(get_current_user)):
    return UserMeResponse(
        id=str(user.id),
        username=user.username,
        email=user.email,
        role=user.role.name,
        is_active=user.is_active,
    )
