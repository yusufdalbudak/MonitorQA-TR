"""GDELT DOC 2.0 API client — no API key required."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

import requests

from modules.models import MentionDraft, SourceType
from modules.utils import parse_datetime, to_iso


GDELT_DOC_URL = "https://api.gdeltproject.org/api/v2/doc/doc"


def is_available() -> bool:
    return True


def fetch(
    keywords: list[str],
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    max_records: int = 50,
) -> tuple[list[MentionDraft], Optional[str]]:
    if not keywords:
        return [], "Anahtar kelime listesi boş"

    query = " OR ".join(f'"{k}"' if " " in k else k for k in keywords[:5])
    end = end_date or datetime.utcnow()
    start = start_date or (end - timedelta(days=7))

    params = {
        "query": query,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": min(max_records, 250),
        "startdatetime": start.strftime("%Y%m%d%H%M%S"),
        "enddatetime": end.strftime("%Y%m%d%H%M%S"),
        "sort": "DateDesc",
    }

    try:
        resp = requests.get(GDELT_DOC_URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return [], f"GDELT API hatası: {e}"
    except ValueError:
        return [], "GDELT yanıtı parse edilemedi"

    articles = data.get("articles", [])
    drafts: list[MentionDraft] = []
    for art in articles:
        drafts.append(
            MentionDraft(
                title=art.get("title", ""),
                content=art.get("seendate", "") + " — " + (art.get("title") or ""),
                url=art.get("url"),
                source_platform=art.get("domain", "GDELT"),
                source_type=SourceType.NEWS,
                published_at=parse_datetime(art.get("seendate")),
            )
        )
    return drafts, None
