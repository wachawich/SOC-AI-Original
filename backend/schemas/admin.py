from pydantic import BaseModel, EmailStr, field_validator
from datetime import datetime
from typing import Optional


class CreateUserRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str = "analyst"  # admin / analyst / readonly


class UpdateUserRequest(BaseModel):
    email: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator('email')
    @classmethod
    def email_must_contain_at(cls, v):
        if v is not None and '@' not in v:
            raise ValueError('Invalid email format')
        return v


class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CreateAPIKeyRequest(BaseModel):
    name: str
    expires_days: Optional[int] = None  # None = never expires


class APIKeyCreatedResponse(BaseModel):
    id: str
    name: str
    key: str          # full key — shown ONCE only
    key_prefix: str
    expires_at: Optional[datetime] = None
    created_at: datetime


class APIKeyResponse(BaseModel):
    id: str
    name: str
    key_prefix: str
    owner_username: str
    is_active: bool
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminStatsResponse(BaseModel):
    total_jobs: int
    pending: int
    processing: int
    completed: int
    failed: int
    avg_processing_ms: int
    total_tokens: int
    avg_tokens: int
    model: str
