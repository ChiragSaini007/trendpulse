"""Parsing helpers for the galleri5 trends CSV's actual field encodings.

The source CSV does not use the pipe-separated (`|`) array format assumed in the original
build prompt. Free-text list fields use `; ` as a separator, percentage-breakdown fields use
`; `-separated "Label X%" pairs, and several fields (top_creators, top_brands,
HUL_brands_mapping, NON_HUL_Competitor_mapping, weekly_posts, weekly_avg_engmt) are inline
JSON. See tech.md for the full list of deviations.
"""

import json
import re


def parse_percent(value: str) -> float | None:
    """'775.0%' -> 775.0 ; '-25.3%' -> -25.3 ; '' -> None"""
    if not value or not value.strip():
        return None
    cleaned = value.strip().rstrip("%")
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_label_percent_pairs(value: str) -> dict[str, float]:
    """'Female 100.0%' or 'Uttarakhand 40.0%; Chhattisgarh 20.0%' -> {label: pct}"""
    result: dict[str, float] = {}
    if not value or not value.strip():
        return result
    for part in value.split(";"):
        part = part.strip()
        if not part:
            continue
        match = re.match(r"^(.*?)\s+([\d.]+)%$", part)
        if match:
            label, pct = match.groups()
            result[label.strip()] = float(pct)
    return result


def parse_semicolon_list(value: str) -> list[str]:
    """Semicolon-separated free text, deduped, order preserved, stripped of blanks."""
    if not value or not value.strip():
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in value.split(";"):
        item = item.strip()
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def parse_json_field(value: str, default):
    """Parses a JSON-encoded CSV cell; returns `default` on empty/malformed input."""
    if not value or not value.strip():
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def parse_time_series(value: str) -> list[dict]:
    parsed = parse_json_field(value, [])
    if not isinstance(parsed, list):
        return []
    return [
        {"time_period": p.get("time_period"), "value": p.get("value")}
        for p in parsed
        if isinstance(p, dict) and "time_period" in p and "value" in p
    ]
