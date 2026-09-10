from typing import Optional
from pydantic import BaseModel, Field


class TimeSeriesPoint(BaseModel):
    time_period: str
    value: float


class Trend(BaseModel):
    """A trend record — shared shape for the `trends` Postgres row and the API/ingest layer.

    Field set follows the CSV schema documented in TrendPulse_Build_Prompt_v2.md, with two
    deviations recorded in tech.md: `subcategory`, `top_audio`, and `sample_posts` are not
    present in the actual source CSV (galleri5-trends-export) and are kept as None rather
    than inferred, per explicit instruction. `category`/`raw_category` are split because the
    source CSV's `category` column is a micro-category (e.g. "Colour Cosmetics") that must be
    mapped onto one of TrendPulse's 7 sellable categories for tier gating to function.
    """

    trend_id: str
    trend_name: str
    type: str  # Content | Product | Topic (source data; spec's schema didn't anticipate this)
    lifecycle_stage: str
    business_group: str

    category: Optional[str] = None  # mapped to one of the 7 TrendPulse categories, or None
    raw_category: str  # original CSV category value, preserved for traceability
    subcategory: Optional[str] = None  # not present in source CSV — kept empty

    description: str

    post_count: int
    unique_creators: int
    total_engagement: int
    avg_engagement: float
    velocity_volume_WoW: Optional[float] = None  # parsed from "775.0%" -> 775.0
    velocity_engagement_WoW: Optional[float] = None

    weekly_posts: list[TimeSeriesPoint] = Field(default_factory=list)
    weekly_avg_engagement: list[TimeSeriesPoint] = Field(default_factory=list)

    gender_split: dict[str, float] = Field(default_factory=dict)
    region_split: dict[str, float] = Field(default_factory=dict)
    languages: dict[str, float] = Field(default_factory=dict)
    organic_vs_paid: dict[str, float] = Field(default_factory=dict)
    top_formats: dict[str, float] = Field(default_factory=dict)

    top_concepts: list[str] = Field(default_factory=list)
    top_hooks: list[str] = Field(default_factory=list)
    top_audio: list[str] = Field(default_factory=list)  # not present in source CSV — kept empty

    top_creators: list[str] = Field(default_factory=list)  # handles, extracted from JSON keys
    creator_post_map: dict[str, list[str]] = Field(default_factory=dict)  # handle -> IG shortcodes
    top_brands: dict[str, list[str]] = Field(default_factory=dict)
    hul_brands_mapping: dict[str, list[str]] = Field(default_factory=dict)
    non_hul_competitor_mapping: dict[str, list[str]] = Field(default_factory=dict)

    sample_posts: list[str] = Field(default_factory=list)  # not present in source CSV — kept empty

    first_detected_at: Optional[str] = None  # not present in source CSV — kept empty
    last_updated_at: Optional[str] = None  # not present in source CSV — kept empty

    is_scoped: bool = True  # False if raw_category didn't map to any of the 7 TrendPulse categories
