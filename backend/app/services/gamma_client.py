"""Gamma's public Generate API (developers.gamma.app) — a plain REST API, distinct from the
Gamma MCP connector (which is scoped to a personal claude.ai session and can't be called from a
deployed backend). Requires GAMMA_API_KEY from a paid Gamma plan (Pro/Ultra/Teams/Business —
API-key access isn't available on Free/Plus).

Generation is fully async: POST /generations returns a generationId immediately; callers poll
GET /generations/{id} until status is "completed"/"failed" (typically 1-3 minutes). See
routes/reports.py for the poll-on-read pattern this drives — no background worker needed.
"""

import httpx

from app.config import settings

GAMMA_BASE_URL = "https://public-api.gamma.app/v1.0"


class GammaNotConfigured(Exception):
    """GAMMA_API_KEY isn't set — routes/reports.py turns this into a 503, not a crash."""


class GammaError(Exception):
    """Non-2xx response from Gamma itself (bad params, insufficient credits, etc.)."""

    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Gamma API error {status_code}: {detail}")


def _headers() -> dict:
    if not settings.gamma_api_key:
        raise GammaNotConfigured("GAMMA_API_KEY is not set")
    return {"X-API-KEY": settings.gamma_api_key, "Content-Type": "application/json"}


async def create_generation(
    input_text: str,
    format: str,
    title: str | None = None,
    theme_id: str | None = None,
    tone: str | None = None,
    audience: str | None = None,
    card_split: str | None = None,
) -> str:
    """Kicks off a generation, returns its generationId. Uses textMode='preserve' since the
    caller (report_synthesis.py) already writes fully-formed report content — Gamma should
    render it as given, not re-expand or condense it."""
    body: dict = {"inputText": input_text, "format": format, "textMode": "preserve"}
    if title:
        body["title"] = title
    if theme_id:
        body["themeId"] = theme_id
    if card_split:
        body["cardSplit"] = card_split
    text_options = {}
    if tone:
        text_options["tone"] = tone
    if audience:
        text_options["audience"] = audience
    if text_options:
        body["textOptions"] = text_options

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(f"{GAMMA_BASE_URL}/generations", headers=_headers(), json=body)
    if response.status_code >= 400:
        raise GammaError(response.status_code, response.text)
    return response.json()["generationId"]


async def get_generation_status(generation_id: str) -> dict:
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(f"{GAMMA_BASE_URL}/generations/{generation_id}", headers=_headers())
    if response.status_code >= 400:
        raise GammaError(response.status_code, response.text)
    data = response.json()
    return {
        "status": data.get("status", "pending"),
        "gamma_url": data.get("gammaUrl"),
        "export_url": data.get("exportUrl"),
        "error": data.get("error"),
    }


async def list_themes(query: str | None = None, limit: int = 50) -> list[dict]:
    params: dict = {"limit": limit}
    if query:
        params["query"] = query
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(f"{GAMMA_BASE_URL}/themes", headers=_headers(), params=params)
    if response.status_code >= 400:
        raise GammaError(response.status_code, response.text)
    return response.json().get("themes", [])


async def match_theme(tone: str | None, brand_name: str | None) -> str | None:
    """Best-effort keyword match of the workspace's tone/brand name against each theme's
    toneKeywords/colorKeywords — the "lightweight" brand guideline approach (no exact custom
    theme support, which would require the brand to hand-build one in Gamma's own editor first).
    Never raises: a theme mismatch or lookup failure should fall back to Gamma's default theme,
    not block report generation."""
    if not tone and not brand_name:
        return None
    try:
        themes = await list_themes()
    except (GammaError, GammaNotConfigured, httpx.HTTPError):
        return None
    needle = f"{tone or ''} {brand_name or ''}".lower()
    for theme in themes:
        keywords = [k.lower() for k in (theme.get("toneKeywords") or []) + (theme.get("colorKeywords") or [])]
        if any(k in needle or needle in k for k in keywords if k):
            return theme.get("id")
    return None
