"""Bluesky searchPosts API client."""

from __future__ import annotations

import os
from typing import Optional

import requests

from modules.models import MentionDraft, SourceType
from modules.utils import parse_datetime


def is_available() -> bool:
    return True


def _get_auth_headers() -> dict:
    handle = os.getenv("BLUESKY_HANDLE")
    password = os.getenv("BLUESKY_APP_PASSWORD")
    if not handle or not password:
        return {}
    try:
        resp = requests.post(
            "https://bsky.social/xrpc/com.atproto.server.createSession",
            json={"identifier": handle, "password": password},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        return {"Authorization": f"Bearer {data.get('accessJwt', '')}"}
    except requests.RequestException:
        return {}


def fetch(keywords: list[str], limit: int = 25) -> tuple[list[MentionDraft], Optional[str]]:
    query = " ".join(keywords[:3])
    headers = _get_auth_headers()
    params = {"q": query, "limit": min(limit, 100)}

    try:
        resp = requests.get(
            "https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts",
            params=params,
            headers=headers,
            timeout=20,
        )
        if resp.status_code == 401 and not headers:
            return [], "Bluesky public endpoint erişilemedi — opsiyonel BLUESKY_HANDLE/PASSWORD deneyin"
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return [], f"Bluesky API hatası: {e}"

    drafts: list[MentionDraft] = []
    for post in data.get("posts", []):
        record = post.get("record", {})
        author = post.get("author", {})
        drafts.append(
            MentionDraft(
                title="",
                content=record.get("text", ""),
                url=f"https://bsky.app/profile/{author.get('handle')}/post/{post.get('uri', '').split('/')[-1]}",
                author=author.get("handle"),
                published_at=parse_datetime(record.get("createdAt")),
                source_platform="Bluesky",
                source_type=SourceType.SOCIAL,
            )
        )
    return drafts, None
