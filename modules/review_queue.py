"""Manual review queue management."""

from __future__ import annotations

from modules.db import db_session
from modules.models import ReviewStatus


QUEUE_CRITERIA_DESCRIPTION = """
Queue'ya düşme kriterleri: exclusion risk yüksek, sentiment confidence düşük,
Talkwalker vs local çelişki, kriz skoru yüksek, relevance orta, kısa/belirsiz içerik,
duplicate cluster yüksek engagement, yabancı dil / TR bağlam belirsiz.
"""


def compute_review_priority(mention: dict) -> float:
    score = 0.0
    if mention.get("exclusion_risk") == "yüksek":
        score += 30
    conf = float(mention.get("sentiment_confidence") or 0)
    if conf < 0.6:
        score += 20
    tw = (mention.get("talkwalker_sentiment") or "").lower()
    local = (mention.get("local_sentiment") or "").lower()
    if tw and local and tw != local and tw in ("pozitif", "negatif") and local in ("pozitif", "negatif"):
        score += 25
    crisis = float(mention.get("crisis_score") or 0)
    if crisis >= 60:
        score += 25
    elif crisis >= 30:
        score += 10
    rel = float(mention.get("relevance_score") or 0)
    if 40 <= rel < 70:
        score += 10
    content = mention.get("content") or mention.get("title") or ""
    if len(content) < 50:
        score += 8
    lang = mention.get("language") or ""
    if lang and lang not in ("tr", "turkish", "unknown", ""):
        score += 5
    return score


def flag_for_review(mention_id: int, reason: str = "") -> None:
    with db_session() as conn:
        conn.execute(
            """UPDATE mentions SET review_status = ?, analyst_note = COALESCE(analyst_note, ?)
               WHERE id = ?""",
            (ReviewStatus.MANUAL_REVIEW.value, reason, mention_id),
        )


def update_mention_action(
    mention_id: int,
    action: str,
    sentiment: str | None = None,
    category: str | None = None,
    note: str | None = None,
) -> None:
    status_map = {
        "dahil": ReviewStatus.INCLUDE.value,
        "exclude": ReviewStatus.EXCLUDE.value,
        "rapora_al": ReviewStatus.REPORT_CANDIDATE.value,
        "reviewed": ReviewStatus.REVIEWED.value,
    }
    status = status_map.get(action, ReviewStatus.REVIEWED.value)
    with db_session() as conn:
        updates = ["review_status = ?"]
        params: list = [status]
        if sentiment:
            updates.append("final_sentiment = ?")
            params.append(sentiment)
        if category:
            updates.append("topic_category = ?")
            params.append(category)
        if note:
            updates.append("analyst_note = ?")
            params.append(note)
        params.append(mention_id)
        conn.execute(
            f"UPDATE mentions SET {', '.join(updates)} WHERE id = ?",
            params,
        )


def get_review_queue(brand_id: int | None = None, limit: int = 100) -> list[dict]:
    with db_session() as conn:
        if brand_id:
            rows = conn.execute(
                """SELECT * FROM mentions
                   WHERE brand_id = ? AND review_status IN ('new', 'manual_review')
                   ORDER BY crisis_score DESC, collected_at DESC LIMIT ?""",
                (brand_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM mentions
                   WHERE review_status IN ('new', 'manual_review')
                   ORDER BY crisis_score DESC, collected_at DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        items = [dict(r) for r in rows]
    for item in items:
        item["review_priority"] = compute_review_priority(item)
    items.sort(key=lambda x: x["review_priority"], reverse=True)
    return items


def auto_flag_mentions(brand_id: int) -> int:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM mentions WHERE brand_id = ? AND review_status = 'new'",
            (brand_id,),
        ).fetchall()
    count = 0
    for row in rows:
        m = dict(row)
        priority = compute_review_priority(m)
        if priority >= 25:
            flag_for_review(m["id"], "Otomatik queue — yüksek öncelik skoru")
            count += 1
    return count
