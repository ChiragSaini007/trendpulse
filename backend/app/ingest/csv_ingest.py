"""CSV ingest pipeline — per TrendPulse_Build_Prompt_v2.md "Data Ingestion" section.

Runs in sequence: parse + validate -> upsert Postgres on trend_id -> generate embeddings for
new/changed records -> upsert Pinecone -> return a report -> log the upload event.

Validated against the actual galleri5-trends-export CSV schema (26 columns), not the build
prompt's assumed 28-column schema — see tech.md "CSV schema deviation" for the diff. The five
spec columns absent from real exports (`subcategory`, `top_audio`, `sample_posts`,
`first_detected_at`, `last_updated_at`) are accepted as optional: present -> used, absent ->
stored as empty/None, never fabricated.
"""

import csv
import io
import uuid
from datetime import datetime, timezone

from app.ingest.category_map import map_category
from app.ingest.parsers import (
    parse_percent,
    parse_label_percent_pairs,
    parse_semicolon_list,
    parse_json_field,
    parse_time_series,
)
from app.models.trend import Trend
from app.services.db import get_pool
from app.services.pinecone_client import ensure_index
from app.services.embeddings import build_embedding_document, embed_texts

REQUIRED_COLUMNS = [
    "trend_id", "trend_name", "type", "lifecycle_stage", "business_group",
    "category", "description", "post_count", "unique_creators", "total_engagement",
    "avg_engagement", "velocity_volume_WoW", "velocity_engagement_WoW", "weekly_posts",
    "weekly_avg_engmt", "gender_split", "region_split", "top_concepts", "top_hooks",
    "top_formats", "languages", "organic_vs_paid", "top_creators", "top_brands",
    "HUL_brands_mapping", "NON_HUL_Competitor_mapping",
]

OPTIONAL_COLUMNS = ["subcategory", "top_audio", "sample_posts", "first_detected_at", "last_updated_at"]

EMBED_BATCH_SIZE = 96

# Column order must match the positional $1..$34 placeholders in UPSERT_SQL below.
TREND_INSERT_COLUMNS = [
    "trend_id", "trend_name", "type", "lifecycle_stage", "business_group", "category",
    "raw_category", "subcategory", "description", "post_count", "unique_creators",
    "total_engagement", "avg_engagement", "velocity_volume_wow", "velocity_engagement_wow",
    "weekly_posts", "weekly_avg_engagement", "gender_split", "region_split", "languages",
    "organic_vs_paid", "top_formats", "top_concepts", "top_hooks", "top_audio", "top_creators",
    "creator_post_map", "top_brands", "hul_brands_mapping", "non_hul_competitor_mapping",
    "sample_posts", "first_detected_at", "last_updated_at", "is_scoped",
]

UPSERT_SQL = f"""
    INSERT INTO trends ({", ".join(TREND_INSERT_COLUMNS)})
    VALUES ({", ".join(f"${i+1}" for i in range(len(TREND_INSERT_COLUMNS)))})
    ON CONFLICT (trend_id) DO UPDATE SET
        {", ".join(f"{c} = EXCLUDED.{c}" for c in TREND_INSERT_COLUMNS if c != "trend_id")},
        updated_at = now()
    RETURNING (xmax = 0) AS inserted
"""


def _row_to_trend(row: dict) -> Trend:
    mapped_category, is_scoped = map_category(row.get("category", ""))

    top_creators_map = parse_json_field(row.get("top_creators", ""), {})
    if not isinstance(top_creators_map, dict):
        top_creators_map = {}

    top_brands = parse_json_field(row.get("top_brands", ""), {})
    hul_mapping = parse_json_field(row.get("HUL_brands_mapping", ""), {})
    non_hul_mapping = parse_json_field(row.get("NON_HUL_Competitor_mapping", ""), {})

    sample_posts_raw = row.get("sample_posts", "")
    sample_posts = parse_semicolon_list(sample_posts_raw) if sample_posts_raw else []

    top_audio_raw = row.get("top_audio", "")
    top_audio = parse_semicolon_list(top_audio_raw) if top_audio_raw else []

    return Trend(
        trend_id=row["trend_id"],
        trend_name=row["trend_name"],
        type=row["type"],
        lifecycle_stage=row["lifecycle_stage"],
        business_group=row["business_group"],
        category=mapped_category,
        raw_category=row["category"],
        subcategory=row.get("subcategory") or None,
        description=row.get("description", ""),
        post_count=int(row.get("post_count") or 0),
        unique_creators=int(row.get("unique_creators") or 0),
        total_engagement=int(row.get("total_engagement") or 0),
        avg_engagement=float(row.get("avg_engagement") or 0),
        velocity_volume_WoW=parse_percent(row.get("velocity_volume_WoW", "")),
        velocity_engagement_WoW=parse_percent(row.get("velocity_engagement_WoW", "")),
        weekly_posts=parse_time_series(row.get("weekly_posts", "")),
        weekly_avg_engagement=parse_time_series(row.get("weekly_avg_engmt", "")),
        gender_split=parse_label_percent_pairs(row.get("gender_split", "")),
        region_split=parse_label_percent_pairs(row.get("region_split", "")),
        languages=parse_label_percent_pairs(row.get("languages", "")),
        organic_vs_paid=parse_label_percent_pairs(row.get("organic_vs_paid", "")),
        top_formats=parse_label_percent_pairs(row.get("top_formats", "")),
        top_concepts=parse_semicolon_list(row.get("top_concepts", "")),
        top_hooks=parse_semicolon_list(row.get("top_hooks", "")),
        top_audio=top_audio,
        top_creators=list(top_creators_map.keys()),
        creator_post_map=top_creators_map,
        top_brands=top_brands if isinstance(top_brands, dict) else {},
        hul_brands_mapping=hul_mapping if isinstance(hul_mapping, dict) else {},
        non_hul_competitor_mapping=non_hul_mapping if isinstance(non_hul_mapping, dict) else {},
        sample_posts=sample_posts,
        first_detected_at=row.get("first_detected_at") or None,
        last_updated_at=row.get("last_updated_at") or None,
        is_scoped=is_scoped,
    )


def _trend_row_values(trend: Trend) -> list:
    data = trend.model_dump()
    return [
        data["trend_id"], data["trend_name"], data["type"], data["lifecycle_stage"],
        data["business_group"], data["category"], data["raw_category"], data["subcategory"],
        data["description"], data["post_count"], data["unique_creators"],
        data["total_engagement"], data["avg_engagement"], data["velocity_volume_WoW"],
        data["velocity_engagement_WoW"], data["weekly_posts"], data["weekly_avg_engagement"],
        data["gender_split"], data["region_split"], data["languages"], data["organic_vs_paid"],
        data["top_formats"], data["top_concepts"], data["top_hooks"], data["top_audio"],
        data["top_creators"], data["creator_post_map"], data["top_brands"],
        data["hul_brands_mapping"], data["non_hul_competitor_mapping"], data["sample_posts"],
        data["first_detected_at"], data["last_updated_at"], data["is_scoped"],
    ]


async def ingest_csv(file_bytes: bytes, uploaded_by: str, filename: str) -> dict:
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    header = reader.fieldnames or []
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        return {
            "status": "rejected",
            "reason": f"Missing required columns: {', '.join(missing)}",
            "ingested": 0, "updated": 0, "skipped": 0, "skip_reasons": [],
        }

    pool = await get_pool()
    ingested, updated, skipped = 0, 0, 0
    skip_reasons: list[str] = []
    to_embed: list[Trend] = []

    async with pool.acquire() as conn:
        for row in reader:
            if not row.get("trend_id"):
                skipped += 1
                skip_reasons.append("row missing trend_id")
                continue
            try:
                trend = _row_to_trend(row)
            except (ValueError, KeyError) as exc:
                skipped += 1
                skip_reasons.append(f"{row.get('trend_id', 'unknown')}: {exc}")
                continue

            was_inserted = await conn.fetchval(UPSERT_SQL, *_trend_row_values(trend))
            if was_inserted:
                ingested += 1
            else:
                updated += 1
            to_embed.append(trend)

    # Embeddings regenerated for every ingested/updated record, per spec.
    index = ensure_index()
    for i in range(0, len(to_embed), EMBED_BATCH_SIZE):
        batch = to_embed[i:i + EMBED_BATCH_SIZE]
        docs = [build_embedding_document(t) for t in batch]
        vectors = await embed_texts(docs)
        upserts = [
            {
                "id": t.trend_id,
                "values": vec,
                "metadata": {
                    "trend_id": t.trend_id,
                    "category": t.category or "",
                    "subcategory": t.subcategory or "",
                    "lifecycle_stage": t.lifecycle_stage,
                    "type": t.type,
                },
            }
            for t, vec in zip(batch, vectors)
        ]
        index.upsert(vectors=upserts)

    # asyncpg's binary protocol requires a native datetime for a timestamptz column — an
    # ISO string (fine inside a jsonb value, since JSON has no native datetime type) raises
    # a DataError if passed positionally to a timestamptz placeholder.
    now_dt = datetime.now(timezone.utc)
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO meta (key, value) VALUES ('last_upload_at', $1) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
            {"timestamp": now_dt.isoformat()},
        )

        report = {
            "status": "complete",
            "ingested": ingested,
            "updated": updated,
            "skipped": skipped,
            "skip_reasons": skip_reasons,
        }

        await conn.execute(
            "INSERT INTO upload_history "
            "(upload_id, filename, uploaded_by, \"timestamp\", status, ingested, updated, skipped, skip_reasons) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)",
            str(uuid.uuid4()), filename, uploaded_by, now_dt, report["status"],
            ingested, updated, skipped, skip_reasons[:50],  # cap logged reasons, full count still in `skipped`
        )

    return report
