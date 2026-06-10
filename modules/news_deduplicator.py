"""News and mention deduplication."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import parse_qs, urlparse, urlunparse

from rapidfuzz import fuzz

from modules.utils import parse_datetime


def canonicalize_url(url: Optional[str]) -> Optional[str]:
    if not url or not str(url).strip():
        return None
    try:
        parsed = urlparse(str(url).strip())
        query = parse_qs(parsed.query)
        clean_params = {
            k: v for k, v in query.items()
            if k.lower() not in ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid")
        }
        new_query = "&".join(f"{k}={v[0]}" for k, v in sorted(clean_params.items()))
        path = parsed.path.rstrip("/") or "/"
        return urlunparse((
            parsed.scheme.lower() or "https",
            parsed.netloc.lower(),
            path,
            "",
            new_query,
            "",
        ))
    except Exception:
        return url


def extract_domain(url: Optional[str]) -> str:
    if not url:
        return ""
    try:
        return urlparse(url).netloc.lower()
    except Exception:
        return ""


def assign_duplicate_clusters(mentions: list[dict], similarity_threshold: int = 85) -> list[dict]:
    """Assign duplicate_cluster_id to mentions list (in-place logic, returns updated)."""
    clusters: list[dict] = []
    url_seen: dict[str, str] = {}

    for m in mentions:
        canon = canonicalize_url(m.get("url") or m.get("canonical_url"))
        m["canonical_url"] = canon
        title = (m.get("title") or m.get("content") or "")[:200]
        pub = parse_datetime(m.get("published_at"))
        domain = extract_domain(canon)

        if canon and canon in url_seen:
            m["duplicate_cluster_id"] = url_seen[canon]
            continue

        assigned = None
        for cluster in clusters:
            if domain and cluster["domain"] and domain != cluster["domain"]:
                continue
            cluster_pub = cluster.get("published_at")
            if pub and cluster_pub:
                if abs((pub - cluster_pub).total_seconds()) > 48 * 3600:
                    continue
            sim = fuzz.token_sort_ratio(title, cluster["title"])
            if sim >= similarity_threshold:
                assigned = cluster["cluster_id"]
                break

        if not assigned:
            assigned = hashlib.md5(f"{domain}:{title[:50]}".encode()).hexdigest()[:12]
            clusters.append({
                "cluster_id": assigned,
                "title": title,
                "domain": domain,
                "published_at": pub,
            })

        m["duplicate_cluster_id"] = assigned
        if canon:
            url_seen[canon] = assigned

    return mentions


def get_cluster_sizes(mentions: list[dict]) -> dict[str, int]:
    sizes: dict[str, int] = {}
    for m in mentions:
        cid = m.get("duplicate_cluster_id")
        if cid:
            sizes[cid] = sizes.get(cid, 0) + 1
    return sizes
