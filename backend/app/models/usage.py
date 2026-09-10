from typing import Optional, Literal
from pydantic import BaseModel


class UsageLog(BaseModel):
    log_id: str
    workspace_id: str
    user_id: str
    conversation_id: Optional[str] = None
    query_text: str
    intent_type: Optional[str] = None
    mapped_category: Optional[str] = None
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    blocked_reason: Optional[Literal["injection", "off_topic", "query_limit", "token_limit"]] = None
    source: Literal["chat", "api_key", "mcp"] = "chat"
    api_key_id: Optional[str] = None
    timestamp: str


class ApiKey(BaseModel):
    key_id: str
    workspace_id: str
    name: str
    hashed_key: str
    key_prefix: str  # first chars shown in UI, e.g. "tp_live_ab12"
    rate_limit_per_minute: Optional[int] = None
    is_mcp_key: bool = False
    last_used_at: Optional[str] = None
    revoked: bool = False
    created_at: str
    created_by: str
