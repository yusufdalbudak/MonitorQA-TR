"""Relevance scoring for mentions."""

from __future__ import annotations

from modules.models import RelevanceResult
from modules.text_normalizer import find_matching_keywords, normalize_text


LOCAL_CONTEXT_WORDS = [
    "türkiye", "turkiye", "istanbul", "ankara", "izmir", "mağaza", "magaza",
    "şube", "sube", "sipariş", "siparis", "kasa", "personel", "teslimat",
]
GLOBAL_CONTEXT_WORDS = [
    "paris", "france", "fransa", "spain", "ispanya", "roma", "rome", "global",
    "leclerc", "delhaize", "waitrose",
]
TRUSTED_NEWS_DOMAINS = [
    "hurriyet", "milliyet", "sabah", "ntv", "cnnturk", "haberturk", "aa.com",
    "anadolu", "bbc", "reuters",
]


def score_relevance(
    text: str,
    include_keywords: list[str],
    exclude_keywords: list[str],
    exception_keywords: list[str],
    competitor_keywords: list[str] | None = None,
    url: str | None = None,
) -> RelevanceResult:
    norm = normalize_text(text)
    reasons: list[str] = []
    score = 50.0

    include_matches = find_matching_keywords(include_keywords, norm.normalized_content, norm.unaccented_content)
    exclude_matches = find_matching_keywords(exclude_keywords, norm.normalized_content, norm.unaccented_content)
    exception_matches = find_matching_keywords(exception_keywords, norm.normalized_content, norm.unaccented_content)

    brand_name = include_keywords[0] if include_keywords else ""
    if brand_name and brand_name.casefold() in norm.unaccented_content:
        score += 30
        reasons.append("Marka tam adı geçiyor (+30)")

    if include_matches:
        score += 20
        reasons.append(f"Marka varyasyonu eşleşti: {', '.join(include_matches[:3])} (+20)")

    local_hits = find_matching_keywords(LOCAL_CONTEXT_WORDS, norm.normalized_content, norm.unaccented_content)
    if local_hits:
        score += 20
        reasons.append(f"Yerel bağlam: {', '.join(local_hits[:3])} (+20)")

    if competitor_keywords:
        comp_hits = find_matching_keywords(competitor_keywords, norm.normalized_content, norm.unaccented_content)
        if comp_hits:
            score += 10
            reasons.append(f"Sektör/rakip bağlamı (+10)")

    if url:
        domain = url.lower()
        if any(d in domain for d in TRUSTED_NEWS_DOMAINS):
            score += 10
            reasons.append("Güvenilir haber kaynağı (+10)")

    global_hits = find_matching_keywords(GLOBAL_CONTEXT_WORDS, norm.normalized_content, norm.unaccented_content)
    if global_hits:
        score -= 30
        reasons.append(f"Global/yurt dışı bağlam: {', '.join(global_hits[:3])} (-30)")
        if len(global_hits) >= 2:
            score -= 15
            reasons.append("Birden fazla yurt dışı sinyal (-15)")

    if exclude_matches and not exception_matches:
        score -= 40
        reasons.append(f"Exclude keyword eşleşti (-40)")
    elif exclude_matches and exception_matches and not global_hits:
        score += 25
        reasons.append(f"Exception keyword eşleşti (+25)")
    elif exception_matches and not global_hits:
        score += 25
        reasons.append(f"Exception keyword eşleşti (+25)")

    if len(norm.normalized_content) < 30:
        score -= 10
        reasons.append("İçerik çok kısa (-10)")

    score = max(0, min(100, score))

    if score >= 70:
        label = "yüksek alaka, rapora aday"
    elif score >= 40:
        label = "orta alaka, manual review"
    else:
        label = "düşük alaka, exclude öner"

    reasons.append(f"Sonuç: {label}")
    return RelevanceResult(score=score, reasons=reasons)
