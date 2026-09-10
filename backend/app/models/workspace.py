from typing import Optional, Literal
from pydantic import BaseModel, Field

Tier = Literal["starter", "professional", "enterprise"]
Role = Literal["owner", "analyst", "viewer"]

TIER_LIMITS = {
    "starter": {"query_limit": 50, "token_budget": 500_000, "category_count": 2},
    "professional": {"query_limit": 150, "token_budget": 2_000_000, "category_count": 4},
    "enterprise": {"query_limit": None, "token_budget": 10_000_000, "category_count": 7},
}


class WorkspaceMember(BaseModel):
    user_id: str
    email: str
    role: Role


class Workspace(BaseModel):
    workspace_id: str
    name: str
    company: str
    tier: Tier = "starter"
    unlocked_categories: list[str] = Field(default_factory=list)
    extra_categories: list[str] = Field(default_factory=list)  # purchased beyond tier default

    members: list[WorkspaceMember] = Field(default_factory=list)

    queries_used_this_month: int = 0
    tokens_used_this_month: int = 0
    token_top_up_balance: int = 0  # purchased top-up tokens, consumed after monthly budget

    billing_cycle_start: Optional[str] = None
    billing_cycle_reset_day: int = 1

    created_at: Optional[str] = None
