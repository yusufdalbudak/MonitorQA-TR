"""CSV/XLSX import pipeline for Talkwalker and manual exports."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from langdetect import detect, LangDetectException

from modules.brand_profiles import get_keyword_lists
from modules.crisis_scorer import score_crisis
from modules.db import db_session
from modules.models import ImportType, ReviewStatus, SourceType
from modules.news_deduplicator import assign_duplicate_clusters, canonicalize_url
from modules.relevance_scorer import score_relevance
from modules.review_queue import compute_review_priority
from modules.sentiment_engine import analyze_sentiment, compare_sentiments
from modules.text_normalizer import find_matching_keywords, normalize_text
from modules.topic_classifier import classify_topic
from modules.utils import normalize_sentiment_label, parse_datetime, safe_json_dumps, to_iso

FIELD_ALIASES = {
    "title": ["title", "headline", "başlık", "baslik", "subject"],
    "content": ["content", "text", "body", "full_text", "içerik", "icerik", "snippet", "summary"],
    "url": ["url", "link", "source_url", "permalink", "article_url"],
    "source": ["source", "source_name", "platform", "media", "kaynak", "domain"],
    "author": ["author", "user", "username", "yazar", "screen_name"],
    "published_at": ["published_at", "date", "datetime", "published", "created_at", "tarih"],
    "sentiment": ["sentiment", "sentiment_label", "tone", "duygu"],
    "engagement": ["engagement", "engagement_count", "interactions", "likes", "score"],
    "reach": ["reach", "audience", "views", "impressions"],
}


def read_file(file_path: str | Path | BytesIO, filename: str = "") -> pd.DataFrame:
    name = filename or (str(file_path) if isinstance(file_path, (str, Path)) else "")
    if name.lower().endswith(".xlsx") or name.lower().endswith(".xls"):
        return pd.read_excel(file_path)
    return pd.read_csv(file_path, encoding="utf-8-sig", on_bad_lines="skip")


def guess_column_mapping(columns: list[str]) -> dict[str, Optional[str]]:
    mapping: dict[str, Optional[str]] = {k: None for k in FIELD_ALIASES}
    lower_cols = {c.lower().strip(): c for c in columns}
    for field, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if alias in lower_cols:
                mapping[field] = lower_cols[alias]
                break
            for col_lower, col_orig in lower_cols.items():
                if alias in col_lower:
                    mapping[field] = col_orig
                    break
            if mapping[field]:
                break
    return mapping


def _detect_language(text: str) -> str:
    if not text or len(text.strip()) < 10:
        return "unknown"
    try:
        return detect(text)
    except LangDetectException:
        return "unknown"


def _infer_source_type(source: str) -> str:
    s = (source or "").lower()
    if any(x in s for x in ("twitter", "x.com", "instagram", "facebook", "linkedin", "tiktok")):
        return SourceType.SOCIAL.value
    if any(x in s for x in ("news", "haber", "gazete", "ntv", "hurriyet")):
        return SourceType.NEWS.value
    if "youtube" in s:
        return SourceType.VIDEO.value
    if "reddit" in s:
        return SourceType.FORUM.value
    if "rss" in s:
        return SourceType.RSS.value
    return SourceType.UNKNOWN.value


def import_mentions(
    df: pd.DataFrame,
    mapping: dict[str, Optional[str]],
    brand_id: int,
    import_type: ImportType = ImportType.TALKWALKER_EXPORT,
    file_name: str = "",
    source_name: str = "Talkwalker Export",
) -> dict[str, Any]:
    keywords = get_keyword_lists(brand_id)
    rows_processed = len(df)
    empty_count = 0
    duplicate_count = 0
    lang_counts: dict[str, int] = {}
    source_counts: dict[str, int] = {}
    sentiment_counts: dict[str, int] = {}

    drafts: list[dict] = []
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()

    for _, row in df.iterrows():
        title = str(row.get(mapping.get("title") or "", "") or "").strip()
        content = str(row.get(mapping.get("content") or "", "") or "").strip()
        if not title and not content:
            empty_count += 1
            continue

        full_text = f"{title} {content}".strip()
        norm = normalize_text(full_text)
        url = str(row.get(mapping.get("url") or "", "") or "").strip() or None
        canon = canonicalize_url(url)

        dedup_key = canon or norm.normalized_content[:100]
        if dedup_key in seen_urls or (not canon and title.casefold() in seen_titles):
            duplicate_count += 1
            continue
        seen_urls.add(dedup_key)
        if title:
            seen_titles.add(title.casefold())

        lang = _detect_language(full_text)
        lang_counts[lang] = lang_counts.get(lang, 0) + 1

        source = str(row.get(mapping.get("source") or "", "") or source_name).strip()
        source_counts[source] = source_counts.get(source, 0) + 1

        tw_sentiment = normalize_sentiment_label(
            str(row.get(mapping.get("sentiment") or "", "") or "").strip() or None
        )
        local = analyze_sentiment(full_text)
        comparison = compare_sentiments(tw_sentiment, local)
        if comparison["local_sentiment"]:
            sentiment_counts[comparison["local_sentiment"]] = (
                sentiment_counts.get(comparison["local_sentiment"], 0) + 1
            )

        include_m = find_matching_keywords(
            keywords["include"], norm.normalized_content, norm.unaccented_content
        )
        exclude_m = find_matching_keywords(
            keywords["exclude"], norm.normalized_content, norm.unaccented_content
        )
        exception_m = find_matching_keywords(
            keywords["exception"], norm.normalized_content, norm.unaccented_content
        )
        risk_m = find_matching_keywords(
            keywords["risk"], norm.normalized_content, norm.unaccented_content
        )

        rel = score_relevance(
            full_text, keywords["include"], keywords["exclude"],
            keywords["exception"], keywords.get("competitor"),
            url=url,
        )
        topic, _, _ = classify_topic(full_text)
        crisis = score_crisis(
            full_text, keywords["risk"], comparison["local_sentiment"],
            engagement=int(row.get(mapping.get("engagement") or 0) or 0),
        )

        pub = parse_datetime(row.get(mapping.get("published_at") if mapping.get("published_at") else None))
        engagement = 0
        try:
            engagement = int(float(row.get(mapping.get("engagement") or 0) or 0))
        except (ValueError, TypeError):
            pass
        reach = 0
        try:
            reach = int(float(row.get(mapping.get("reach") or 0) or 0))
        except (ValueError, TypeError):
            pass

        mention = {
            "brand_id": brand_id,
            "source_platform": source,
            "source_type": _infer_source_type(source),
            "title": title or None,
            "content": content or title,
            "original_content": full_text,
            "normalized_content": norm.normalized_content,
            "url": url,
            "canonical_url": canon,
            "author": str(row.get(mapping.get("author") or "", "") or "").strip() or None,
            "published_at": to_iso(pub),
            "language": lang,
            "engagement_count": engagement,
            "reach": reach,
            "talkwalker_sentiment": tw_sentiment,
            "local_sentiment": comparison["local_sentiment"],
            "final_sentiment": comparison["final_sentiment"],
            "sentiment_confidence": comparison["confidence"],
            "matched_include_keywords": safe_json_dumps(include_m),
            "matched_exclude_keywords": safe_json_dumps(exclude_m),
            "matched_exception_keywords": safe_json_dumps(exception_m),
            "matched_risk_keywords": safe_json_dumps(risk_m),
            "relevance_score": rel.score,
            "crisis_score": crisis.score,
            "topic_category": topic,
            "review_status": ReviewStatus.MANUAL_REVIEW.value
            if comparison["needs_manual_review"] or crisis.score >= 60
            else ReviewStatus.NEW.value,
        }
        drafts.append(mention)

    drafts = assign_duplicate_clusters(drafts)

    with db_session() as conn:
        cur = conn.execute(
            """INSERT INTO imported_batches
               (brand_id, source_name, file_name, import_type, row_count, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (brand_id, source_name, file_name, import_type.value, len(drafts), ""),
        )
        batch_id = cur.lastrowid

        insert_sql = """
            INSERT INTO mentions (
                batch_id, brand_id, source_platform, source_type, title, content,
                original_content, normalized_content, url, canonical_url, author,
                published_at, language, engagement_count, reach,
                talkwalker_sentiment, local_sentiment, final_sentiment, sentiment_confidence,
                matched_include_keywords, matched_exclude_keywords, matched_exception_keywords,
                matched_risk_keywords, relevance_score, crisis_score, topic_category,
                duplicate_cluster_id, review_status
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """
        for m in drafts:
            conn.execute(
                insert_sql,
                (
                    batch_id, m["brand_id"], m["source_platform"], m["source_type"],
                    m["title"], m["content"], m["original_content"], m["normalized_content"],
                    m["url"], m["canonical_url"], m["author"], m["published_at"],
                    m["language"], m["engagement_count"], m["reach"],
                    m["talkwalker_sentiment"], m["local_sentiment"], m["final_sentiment"],
                    m["sentiment_confidence"],
                    m["matched_include_keywords"], m["matched_exclude_keywords"],
                    m["matched_exception_keywords"], m["matched_risk_keywords"],
                    m["relevance_score"], m["crisis_score"], m["topic_category"],
                    m.get("duplicate_cluster_id"), m["review_status"],
                ),
            )

    return {
        "batch_id": batch_id,
        "rows_processed": rows_processed,
        "imported": len(drafts),
        "empty_count": empty_count,
        "duplicate_count": duplicate_count,
        "lang_counts": lang_counts,
        "source_counts": source_counts,
        "sentiment_counts": sentiment_counts,
        "turkish_count": lang_counts.get("tr", 0),
        "foreign_count": sum(v for k, v in lang_counts.items() if k not in ("tr", "unknown")),
    }


def get_mentions(
    brand_id: int | None = None,
    batch_id: int | None = None,
    limit: int = 1000,
) -> list[dict]:
    with db_session() as conn:
        if batch_id:
            rows = conn.execute(
                "SELECT * FROM mentions WHERE batch_id = ? ORDER BY published_at DESC LIMIT ?",
                (batch_id, limit),
            ).fetchall()
        elif brand_id:
            rows = conn.execute(
                "SELECT * FROM mentions WHERE brand_id = ? ORDER BY published_at DESC LIMIT ?",
                (brand_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM mentions ORDER BY published_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def get_batches(brand_id: int | None = None) -> list[dict]:
    with db_session() as conn:
        if brand_id:
            rows = conn.execute(
                "SELECT * FROM imported_batches WHERE brand_id = ? ORDER BY imported_at DESC",
                (brand_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM imported_batches ORDER BY imported_at DESC",
            ).fetchall()
        return [dict(r) for r in rows]
