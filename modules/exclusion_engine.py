"""Exclusion filter simulation and risk assessment."""

from __future__ import annotations

from modules.models import ExclusionResult, ExclusionRisk
from modules.text_normalizer import find_matching_keywords, normalize_text

NEGATIVE_EXPERIENCE_WORDS = [
    "bitik", "kötü", "şikayet", "rezalet", "berbat", "mağdur", "pahalı", "bekledik",
    "eksik", "bozuk", "yavaş", "ilgisiz",
]
LOCAL_EXCEPTION_CONTEXT = [
    "türkiye", "istanbul", "ankara", "izmir", "mağaza", "kasa", "sipariş", "personel",
    "ürün", "sabancı", "carrefoursa", "teslimat", "indirim",
]
FOREIGN_CONTEXT = [
    "paris", "france", "fransa", "spain", "ispanya", "roma", "rome", "leclerc",
    "delhaize", "global",
]


def assess_exclusion(
    text: str,
    exclude_keywords: list[str],
    exception_keywords: list[str],
    include_keywords: list[str] | None = None,
    local_sentiment: str | None = None,
    relevance_score: float = 50.0,
) -> ExclusionResult:
    norm = normalize_text(text)
    exclude_matches = find_matching_keywords(
        exclude_keywords, norm.normalized_content, norm.unaccented_content
    )
    exception_matches = find_matching_keywords(
        exception_keywords, norm.normalized_content, norm.unaccented_content
    )

    has_brand = bool(
        include_keywords
        and find_matching_keywords(
            include_keywords, norm.normalized_content, norm.unaccented_content
        )
    )

    exclusion_candidate = bool(exclude_matches) and not bool(exception_matches)

    neg_hits = find_matching_keywords(
        NEGATIVE_EXPERIENCE_WORDS, norm.normalized_content, norm.unaccented_content
    )
    local_hits = find_matching_keywords(
        LOCAL_EXCEPTION_CONTEXT, norm.normalized_content, norm.unaccented_content
    )
    foreign_hits = find_matching_keywords(
        FOREIGN_CONTEXT, norm.normalized_content, norm.unaccented_content
    )

    risk_score = 50
    explanations: list[str] = []

    if foreign_hits and not local_hits:
        risk_score -= 30
        explanations.append("Yurt dışı/global bağlam gibi görünüyor")

    if local_hits:
        risk_score += 25
        explanations.append(f"Türkiye/mağaza bağlamı: {', '.join(local_hits[:3])}")

    if neg_hits:
        risk_score += 30
        explanations.append(f"Negatif müşteri deneyimi sinyalleri: {', '.join(neg_hits[:3])}")

    if local_sentiment == "negatif":
        risk_score += 15
        explanations.append("Local sentiment negatif")

    if len(norm.normalized_content) < 40:
        risk_score += 10
        explanations.append("İçerik kısa ve bağlamsız")

    if exception_matches:
        risk_score -= 40
        explanations.append(f"Exception keyword eşleşti: {', '.join(exception_matches[:3])}")
        exclusion_candidate = False

    if risk_score >= 70:
        risk = ExclusionRisk.YUKSEK
        recommendation = "exclude etme / manual review"
    elif risk_score >= 40:
        risk = ExclusionRisk.ORTA
        recommendation = "manual review"
    else:
        risk = ExclusionRisk.DUSUK
        recommendation = "exclude"

    if not exclude_matches:
        exclusion_candidate = False
        recommendation = "dahil bırak"
        risk = ExclusionRisk.DUSUK
        if has_brand:
            explanations.append("Exclude keyword eşleşmedi — dahil bırak")

    if exception_matches and exclude_matches:
        recommendation = "dahil bırak"
        exclusion_candidate = False
        risk = ExclusionRisk.DUSUK

    explanation = "; ".join(explanations) if explanations else "Standart exclusion değerlendirmesi"
    return ExclusionResult(
        exclusion_candidate=exclusion_candidate,
        matched_exclude_keywords=exclude_matches,
        matched_exception_keywords=exception_matches,
        exclusion_risk=risk,
        recommendation=recommendation,
        explanation=explanation,
    )


def run_exclusion_simulation(
    mentions: list[dict],
    exclude_keywords: list[str],
    exception_keywords: list[str],
    include_keywords: list[str] | None = None,
) -> list[dict]:
    results = []
    for m in mentions:
        text = " ".join(filter(None, [m.get("title"), m.get("content")]))
        result = assess_exclusion(
            text,
            exclude_keywords,
            exception_keywords,
            include_keywords,
            local_sentiment=m.get("local_sentiment"),
            relevance_score=float(m.get("relevance_score") or 0),
        )
        results.append({
            **m,
            "matched_exclude_keywords": ", ".join(result.matched_exclude_keywords),
            "matched_exception_keywords": ", ".join(result.matched_exception_keywords),
            "exclusion_candidate": result.exclusion_candidate,
            "exclusion_risk": result.exclusion_risk.value,
            "recommended_action": result.recommendation,
            "exclusion_explanation": result.explanation,
        })
    return results
