"""YouTube Data API client — optional, free quota limited."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Optional

import requests

from modules.models import MentionDraft, SourceType
from modules.utils import get_setting


def is_available() -> bool:
    return bool(get_setting("youtube_api_key") or os.getenv("YOUTUBE_API_KEY"))


def fetch(keywords: list[str], max_results: int = 15) -> tuple[list[MentionDraft], Optional[str]]:
    api_key = get_setting("youtube_api_key") or os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        return [], "YouTube API key .env dosyasında tanımlı değil — modül devre dışı"

    query = " ".join(keywords[:3])
    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": min(max_results, 50),
        "key": api_key,
    }

    try:
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params=params,
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return [], f"YouTube API hatası: {e}"

    drafts: list[MentionDraft] = []
    for item in data.get("items", []):
        vid = item.get("id", {}).get("videoId", "")
        snippet = item.get("snippet", {})
        drafts.append(
            MentionDraft(
                title=snippet.get("title", ""),
                content=snippet.get("description", ""),
                url=f"https://www.youtube.com/watch?v={vid}",
                author=snippet.get("channelTitle"),
                published_at=datetime.fromisoformat(
                    snippet.get("publishedAt", "").replace("Z", "+00:00")
                ) if snippet.get("publishedAt") else None,
                source_platform="YouTube",
                source_type=SourceType.VIDEO,
            )
        )
    return drafts, "YouTube API ücretsiz kota sınırlıdır — arama başına 100 birim harcanır"
