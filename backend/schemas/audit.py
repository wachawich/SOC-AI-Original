from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class AuditLogResponse(BaseModel):
    id: int
    event_type: str
    actor_type: str
    actor_label: Optional[str] = None
    endpoint: Optional[str] = None
    http_method: Optional[str] = None
    ip_address: Optional[str] = None
    job_id: Optional[str] = None
    prompt_snapshot: Optional[str] = None
    ai_response_snapshot: Optional[str] = None
    status_code: Optional[int] = None
    duration_ms: Optional[int] = None
    extra_data: Optional[dict] = None
    timestamp: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    total: int
    items: list[AuditLogResponse]
