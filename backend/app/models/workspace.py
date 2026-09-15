from typing import Optional, Literal
from pydantic import BaseModel, Field

Tier = Literal["starter", "professional", "enterprise"]
Role = Literal["owner", "analyst", "viewer"]

TIER_LIMITS = {
    "starter": {"query_limit": 50, "token_budget": 500_000, "category_count": 2},
    "professional": {"query_limit": 150, "token_budget": 2_000_000, "category_count": 4},
    "enterprise": {"query_limit": None, "token_budget": 10_000_000, "category_count": 7},
}

# Single source of truth for what each tier includes — read by both the entitlement checks
# (public_api.py, api_keys.py) and the billing page's plan cards, so the two can't drift out of
# sync the way the API/MCP gate briefly did.
#
# `multiplatform` (Reddit/Pinterest/YouTube) and `google_trends` are listed here as advertised
# plan entitlements only — there is no real ingestion pipeline for either yet (the product is
# Instagram-only today: CSV ingest -> Pinecone embeddings -> hybrid search). Same status as
# `report_generation`: shown on Billing, not wired to a working feature. Don't gate real routes
# on these two until that pipeline exists.
TIER_FEATURES = {
    "starter": {"mcp": True, "api_access": False, "report_generation": False, "multiplatform": False, "google_trends": True},
    "professional": {"mcp": True, "api_access": True, "report_generation": True, "multiplatform": True, "google_trends": True},
    "enterprise": {"mcp": True, "api_access": True, "report_generation": True, "multiplatform": True, "google_trends": True},
}

# Enforced in workspace.py::invite_member — None means unlimited.
TIER_SEAT_LIMITS = {"starter": 3, "professional": 10, "enterprise": None}

# Prices are ranges in the product spec (e.g. "₹4-5L") — billing uses the low end of each range
# as the actual charged amount, since a mock payment flow needs one concrete number.
TIER_PRICING_INR = {
    "starter": {"monthly_price": 400_000, "display": "₹4-5L/month"},
    "professional": {"monthly_price": 800_000, "display": "₹8-10L/month"},
    "enterprise": {"monthly_price": 1_500_000, "display": "₹15-20L/month"},
}
EXTRA_CATEGORY_PRICE_INR = 150_000  # ₹1.5L/month
TOKEN_TOP_UP_PACKS = {
    "500k": {"tokens": 500_000, "price_inr": 25_000},
    "2m": {"tokens": 2_000_000, "price_inr": 75_000},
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
