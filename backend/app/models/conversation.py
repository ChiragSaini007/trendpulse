from typing import Optional, Literal
from pydantic import BaseModel, Field

Sender = Literal["user", "assistant"]


class FollowUpChip(BaseModel):
    label: str
    query: str


class Message(BaseModel):
    message_id: str
    sender: Sender
    text: str
    trend_ids: list[str] = Field(default_factory=list)  # trends rendered as cards in this message
    follow_ups: list[FollowUpChip] = Field(default_factory=list)
    token_usage: Optional[dict] = None  # {input_tokens, output_tokens, total_tokens}
    blocked_reason: Optional[Literal["injection", "off_topic", "query_limit", "token_limit"]] = None
    created_at: Optional[str] = None


class Conversation(BaseModel):
    conversation_id: str
    workspace_id: str
    created_by: str  # user_id
    title: str = "New chat"
    category_scope: Optional[str] = None  # active category filter chip, if any
    messages: list[Message] = Field(default_factory=list)
    token_usage_total: int = 0
    created_at: Optional[str] = None
    last_active_at: Optional[str] = None
