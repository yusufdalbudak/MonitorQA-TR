"""RSS feed importer for Google Alerts and Talkwalker Alerts."""

from __future__ import annotations

from typing import Optional

import feedparser

from modules.models import MentionDraft, SourceType
from modules.utils import parse_datetime


def fetch_feed(feed_url: str, source_name: str = "RSS") -> tuple[list[MentionDraft], Optional[str]]:
    if not feed_url or not feed_url.strip():
        return [], "RSS URL boş"

    try:
        parsed = feedparser.parse(feed_url.strip())
    except Exception as e:
        return [], f"RSS okuma hatası: {e}"

    if parsed.bozo and not parsed.entries:
        return [], f"RSS feed hatası: {parsed.get('bozo_exception', 'Geçersiz feed')}"

    feed_title = parsed.feed.get("title", source_name)
    drafts: list[MentionDraft] = []
    seen_links: set[str] = set()

    for entry in parsed.entries:
        link = entry.get("link", "")
        if link in seen_links:
            continue
        seen_links.add(link)

        summary = entry.get("summary", entry.get("description", ""))
        drafts.append(
            MentionDraft(
                title=entry.get("title", ""),
                content=summary or entry.get("title", ""),
                url=link,
                author=entry.get("author"),
                published_at=parse_datetime(entry.get("published")),
                source_platform=feed_title,
                source_type=SourceType.RSS,
            )
        )
    return drafts, None


def is_available() -> bool:
    return True
