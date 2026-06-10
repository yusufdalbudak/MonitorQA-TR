"""Reddit API client — optional, requires OAuth credentials."""

from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Optional

import requests

from modules.models import MentionDraft, SourceType
from modules.utils import get_setting


def _reddit_creds() -> tuple[str, str, str]:
    client_id = get_setting("reddit_client_id") or os.getenv("REDDIT_CLIENT_ID", "")
    client_secret = get_setting("reddit_client_secret") or os.getenv("REDDIT_CLIENT_SECRET", "")
    user_agent = get_setting("reddit_user_agent") or os.getenv("REDDIT_USER_AGENT", "MonitorQA_TR/0.1")
    return client_id, client_secret, user_agent


def is_available() -> bool:
    cid, secret, _ = _reddit_creds()
    return bool(cid and secret)


def _get_token() -> Optional[str]:
    client_id, client_secret, user_agent = _reddit_creds()
    if not client_id or not client_secret:
        return None
    try:
        resp = requests.post(
            "https://www.reddit.com/api/v1/access_token",
            auth=(client_id, client_secret),
            data={"grant_type": "client_credentials"},
            headers={"User-Agent": user_agent},
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json().get("access_token")
    except requests.RequestException:
        return None


def fetch(
    keywords: list[str],
    subreddit: Optional[str] = None,
    limit: int = 25,
) -> tuple[list[MentionDraft], Optional[str]]:
    if not is_available():
        return [], "Reddit API anahtarları .env dosyasında tanımlı değil — modül devre dışı"

    token = _get_token()
    if not token:
        return [], "Reddit OAuth token alınamadı"

    _, _, user_agent = _reddit_creds()
    query = " OR ".join(keywords[:3])
    if subreddit:
        url = f"https://oauth.reddit.com/r/{subreddit}/search"
    else:
        url = "https://oauth.reddit.com/search"

    headers = {"Authorization": f"Bearer {token}", "User-Agent": user_agent}
    params = {"q": query, "limit": min(limit, 100), "sort": "new", "restrict_sr": bool(subreddit)}

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=20)
        remaining = resp.headers.get("x-ratelimit-remaining")
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return [], f"Reddit API hatası: {e}"

    drafts: list[MentionDraft] = []
    for child in data.get("data", {}).get("children", []):
        post = child.get("data", {})
        drafts.append(
            MentionDraft(
                title=post.get("title", ""),
                content=post.get("selftext") or post.get("title", ""),
                url=f"https://reddit.com{post.get('permalink', '')}",
                author=post.get("author"),
                published_at=datetime.utcfromtimestamp(post.get("created_utc", 0)),
                source_platform=f"reddit/r/{post.get('subreddit', '')}",
                source_type=SourceType.FORUM,
                engagement_count=post.get("score", 0),
            )
        )
    if remaining and float(remaining) < 5:
        time.sleep(2)
    return drafts, None
