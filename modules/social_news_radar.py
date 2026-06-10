"""Social News Radar orchestrator."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from modules import (
    bluesky_client,
    gdelt_client,
    mastodon_client,
    reddit_client,
    rss_importer,
    youtube_client,
)
from modules.brand_profiles import get_keyword_lists
from modules.crisis_scorer import score_crisis
from modules.csv_importer import get_mentions
from modules.db import db_session
from modules.models import ImportType, MentionDraft, ReviewStatus, SourceType
from modules.news_deduplicator import assign_duplicate_clusters, canonicalize_url
from modules.relevance_scorer import score_relevance
from modules.sentiment_engine import analyze_sentiment
from modules.text_normalizer import normalize_text
from modules.topic_classifier import classify_topic
from modules.url_metadata_extractor import fetch_url
from modules.utils import safe_json_dumps, to_iso

SOURCE_MODULES = {
    "gdelt": gdelt_client,
    "rss": rss_importer,
    "reddit": reddit_client,
    "youtube": youtube_client,
    "bluesky": bluesky_client,
    "mastodon": mastodon_client,
}


def get_available_sources() -> dict[str, dict]:
    return {
        "gdelt": {"name": "GDELT DOC API", "available": gdelt_client.is_available(), "needs_key": False},
        "rss": {"name": "Google/Talkwalker Alerts RSS", "available": True, "needs_key": False},
        "reddit": {"name": "Reddit API", "available": reddit_client.is_available(), "needs_key": True},
        "youtube": {"name": "YouTube Data API", "available": youtube_client.is_available(), "needs_key": True},
        "bluesky": {"name": "Bluesky searchPosts", "available": bluesky_client.is_available(), "needs_key": False},
        "mastodon": {"name": "Mastodon Search", "available": mastodon_client.is_available(), "needs_key": False},
        "manual_url": {"name": "Manuel URL", "available": True, "needs_key": False},
    }


def _draft_to_mention(draft: MentionDraft, brand_id: int, keywords: dict) -> dict:
    full_text = f"{draft.title or ''} {draft.content}".strip()
    norm = normalize_text(full_text)
    local = analyze_sentiment(full_text)
    rel = score_relevance(
        full_text, keywords["include"], keywords["exclude"],
        keywords["exception"], keywords.get("competitor"), url=draft.url,
    )
    topic, _, _ = classify_topic(full_text)
    crisis = score_crisis(full_text, keywords["risk"], local.label.value, draft.engagement_count)

    review = ReviewStatus.NEW.value
    if crisis.score >= 60 or rel.score < 40:
        review = ReviewStatus.MANUAL_REVIEW.value
    elif rel.score >= 70:
        review = ReviewStatus.REPORT_CANDIDATE.value

    return {
        "brand_id": brand_id,
        "source_platform": draft.source_platform,
        "source_type": draft.source_type.value if hasattr(draft.source_type, "value") else draft.source_type,
        "title": draft.title,
        "content": draft.content,
        "original_content": full_text,
        "normalized_content": norm.normalized_content,
        "url": draft.url,
        "canonical_url": canonicalize_url(draft.url),
        "author": draft.author,
        "published_at": to_iso(draft.published_at),
        "local_sentiment": local.label.value,
        "final_sentiment": local.label.value,
        "sentiment_confidence": local.confidence,
        "relevance_score": rel.score,
        "crisis_score": crisis.score,
        "topic_category": topic,
        "review_status": review,
        "engagement_count": draft.engagement_count,
        "reach": draft.reach,
    }


def collect_from_sources(
    brand_id: int,
    sources: list[str],
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    rss_url: Optional[str] = None,
    manual_url: Optional[str] = None,
    subreddit: Optional[str] = None,
) -> dict:
    keywords = get_keyword_lists(brand_id)
    include = keywords.get("include", [])
    all_drafts: list[MentionDraft] = []
    errors: list[str] = []
    warnings: list[str] = []

    for source in sources:
        if source == "gdelt":
            drafts, err = gdelt_client.fetch(include, start_date, end_date)
            if err:
                errors.append(err)
            all_drafts.extend(drafts)
        elif source == "rss":
            if not rss_url:
                errors.append("RSS URL gerekli")
                continue
            drafts, err = rss_importer.fetch_feed(rss_url)
            if err:
                errors.append(err)
            all_drafts.extend(drafts)
        elif source == "reddit":
            drafts, err = reddit_client.fetch(include, subreddit=subreddit)
            if err:
                errors.append(err)
            all_drafts.extend(drafts)
        elif source == "youtube":
            drafts, warn = youtube_client.fetch(include)
            if warn:
                warnings.append(warn)
            all_drafts.extend(drafts)
        elif source == "bluesky":
            drafts, err = bluesky_client.fetch(include)
            if err:
                errors.append(err)
            all_drafts.extend(drafts)
        elif source == "mastodon":
            drafts, err = mastodon_client.fetch(include)
            if err:
                errors.append(err)
            all_drafts.extend(drafts)
        elif source == "manual_url":
            if not manual_url:
                errors.append("Manuel URL gerekli")
                continue
            draft, err = fetch_url(manual_url)
            if err:
                errors.append(err)
            elif draft:
                all_drafts.append(draft)

    mentions = [_draft_to_mention(d, brand_id, keywords) for d in all_drafts]
    mentions = assign_duplicate_clusters(mentions)

    with db_session() as conn:
        cur = conn.execute(
            """INSERT INTO imported_batches
               (brand_id, source_name, import_type, row_count, notes)
               VALUES (?, ?, ?, ?, ?)""",
            (brand_id, ",".join(sources), ImportType.GDELT.value, len(mentions), ""),
        )
        batch_id = cur.lastrowid
        for m in mentions:
            conn.execute(
                """INSERT INTO mentions (
                    batch_id, brand_id, source_platform, source_type, title, content,
                    original_content, normalized_content, url, canonical_url, author,
                    published_at, local_sentiment, final_sentiment, sentiment_confidence,
                    relevance_score, crisis_score, topic_category, duplicate_cluster_id,
                    review_status, engagement_count, reach
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    batch_id, m["brand_id"], m["source_platform"], m["source_type"],
                    m["title"], m["content"], m["original_content"], m["normalized_content"],
                    m["url"], m["canonical_url"], m["author"], m["published_at"],
                    m["local_sentiment"], m["final_sentiment"], m["sentiment_confidence"],
                    m["relevance_score"], m["crisis_score"], m["topic_category"],
                    m.get("duplicate_cluster_id"), m["review_status"],
                    m["engagement_count"], m["reach"],
                ),
            )

    return {
        "batch_id": batch_id,
        "collected": len(mentions),
        "errors": errors,
        "warnings": warnings,
    }
