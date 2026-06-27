from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ApiResponse(BaseModel):
    ok: bool = True
    message: str = "ok"


class EventEnvelope(BaseModel):
    type: str
    call_id: str
    payload: dict[str, Any]
    created_at: datetime


class ErrorResponse(BaseModel):
    detail: str
