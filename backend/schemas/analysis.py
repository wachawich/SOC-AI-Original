from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class AnalyzeRequest(BaseModel):
    alert_id: str
    alert_name: str
    raw_log: str
    prompt: str  # instruction from SOAR Playbook — raw_log will be appended by the system


class JobQueuedResponse(BaseModel):
    job_id: str
    status: str = "queued"
    estimated_wait_seconds: int = 60


class JobStatusResponse(BaseModel):
    job_id: str
    alert_id: str
    alert_name: str
    raw_log: str
    prompt: str
    status: str
    ai_response: Optional[str] = None
    error_message: Optional[str] = None
    model_used: Optional[str] = None
    processing_time_ms: Optional[int] = None
    tokens_prompt: Optional[int] = None
    tokens_eval: Optional[int] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    total: int
    items: list[JobStatusResponse]
