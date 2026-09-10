from typing import Optional, Literal
from pydantic import BaseModel, Field

Role = Literal["owner", "analyst", "viewer", "admin"]


class SecurityFlagEvent(BaseModel):
    flag_type: Literal["rate_abuse", "extraction_pattern", "prompt_injection"]
    detail: str
    timestamp: str


class User(BaseModel):
    user_id: str  # Clerk user id
    email: str
    workspace_id: Optional[str] = None
    role: Role = "viewer"

    queries_used_this_month: int = 0
    tokens_used_this_month: int = 0

    security_flags: list[SecurityFlagEvent] = Field(default_factory=list)
    suspended: bool = False

    created_at: Optional[str] = None
