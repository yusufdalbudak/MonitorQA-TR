"""Crisis risk scoring for mentions."""

from __future__ import annotations

from modules.models import CrisisResult, SentimentLabel
from modules.text_normalizer import find_matching_keywords, normalize_text
from modules.utils import load_yaml

HIGH_RISK_WORDS = {
    "boykot", "skandal", "zehirlenme", "dava", "ifşa", "kvkk", "veri sızıntısı",
    "ölüm", "yaralanma", "hacklendi", "yangın", "taciz",
}


def _load_default_risk_keywords() -> list[str]:
    data = load_yaml("turkish_risk_keywords.yaml")
    return data.get("words", [])


def score_crisis(
    text: str,
    risk_keywords: list[str] | None = None,
    sentiment: str | None = None,
    engagement: int = 0,
    duplicate_cluster_size: int = 1,
    source_diversity: int = 1,
) -> CrisisResult:
    norm = normalize_text(text)
    risk_kws = risk_keywords or _load_default_risk_keywords()
    reasons: list[str] = []
    score = 0.0

    risk_matches = find_matching_keywords(risk_kws, norm.normalized_content, norm.unaccented_content)
    if risk_matches:
        high = [r for r in risk_matches if r.lower().rstrip("*") in HIGH_RISK_WORDS]
        if high:
            score += 40
            reasons.append(f"Yüksek riskli kelimeler: {', '.join(high)} (+40)")
        else:
            score += 25
            reasons.append(f"Risk keyword eşleşmesi: {', '.join(risk_matches[:3])} (+25)")

    if sentiment in (SentimentLabel.NEGATIF.value, "negatif", "negative"):
        score += 20
        reasons.append("Negatif sentiment (+20)")

    if engagement >= 1000:
        score += 15
        reasons.append(f"Yüksek engagement ({engagement}) (+15)")
    elif engagement >= 100:
        score += 8
        reasons.append(f"Orta engagement ({engagement}) (+8)")

    if duplicate_cluster_size >= 3:
        score += 15
        reasons.append(f"Aynı haber {duplicate_cluster_size} kaynakta tekrarlandı (+15)")
    elif duplicate_cluster_size >= 2:
        score += 8
        reasons.append("Haber tekrarı tespit edildi (+8)")

    if source_diversity >= 3:
        score += 10
        reasons.append("Çoklu kaynak çeşitliliği (+10)")

    score = max(0, min(100, score))

    if score >= 80:
        level = "kritik"
    elif score >= 60:
        level = "yüksek"
    elif score >= 30:
        level = "orta"
    else:
        level = "düşük"

    if level in ("yüksek", "kritik"):
        reasons.append("Bu konu kriz riski taşıyor")

    return CrisisResult(score=score, reasons=reasons, level=level)
