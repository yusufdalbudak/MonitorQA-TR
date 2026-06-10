"""Mastodon Search API client."""

from __future__ import annotations

import os
import re
from typing import Optional

import requests
from bs4 import BeautifulSoup

from modules.models import MentionDraft, SourceType
from modules.utils import get_setting, parse_datetime


def is_available() -> bool:
    instance = os.getenv("MASTODON_INSTANCE_URL") or get_setting("mastodon_instance_url")
    return bool(instance)


def _strip_html(html: str) -> str:
    return BeautifulSoup(html or "", "html.parser").get_text(separator=" ", strip=True)


def fetch(keywords: list[str], limit: int = 20) -> tuple[list[MentionDraft], Optional[str]]:
    instance = (os.getenv("MASTODON_INSTANCE_URL") or get_setting("mastodon_instance_url", "")).rstrip("/")
    token = os.getenv("MASTODON_ACCESS_TOKEN") or get_setting("mastodon_access_token", "")

    if not instance:
        return [], "Mastodon instance URL tanımlı değil — Ayarlar'dan girin"

    query = " ".join(keywords[:3])
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        resp = requests.get(
            f"{instance}/api/v2/search",
            params={"q": query, "type": "statuses", "limit": min(limit, 40)},
            headers=headers,
            timeout=20,
        )
        if resp.status_code == 401:
            return [], "Mastodon arama için access token gerekebilir — Ayarlar'dan ekleyin"
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return [], f"Mastodon API hatası: {e}"

    drafts: list[MentionDraft] = []
    for status in data.get("statuses", []):
        content = _strip_html(status.get("content", ""))
        acct = status.get("account", {})
        drafts.append(
            MentionDraft(
                title="",
                content=content,
                url=status.get("url"),
                author=acct.get("username"),
                published_at=parse_datetime(status.get("created_at")),
                source_platform=f"Mastodon/{instance}",
                source_type=SourceType.SOCIAL,
                engagement_count=status.get("favourites_count", 0),
            )
        )
    return drafts, None
