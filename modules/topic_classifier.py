"""Topic classification based on brand category dictionaries."""

from __future__ import annotations

from modules.text_normalizer import find_matching_keywords, normalize_text
from modules.utils import load_yaml


def _default_category_map() -> dict[str, dict]:
    data = load_yaml("default_categories.yaml")
    return data.get("categories", {})


def classify_topic(
    text: str,
    custom_categories: dict[str, dict] | None = None,
) -> tuple[str, float, str]:
    norm = normalize_text(text)
    categories = custom_categories or _default_category_map()

    best_cat = "Diğer"
    best_score = 0
    best_match = ""

    for cat_name, cat_data in categories.items():
        if cat_name == "Diğer":
            continue
        keywords = cat_data.get("keywords", [])
        weight = cat_data.get("weight", 1)
        hits = find_matching_keywords(keywords, norm.normalized_content, norm.unaccented_content)
        score = len(hits) * weight
        if score > best_score:
            best_score = score
            best_cat = cat_name
            best_match = ", ".join(hits[:3])

    if best_score == 0:
        return "Diğer", 0.3, "Kategori eşleşmesi bulunamadı"

    confidence = min(0.95, 0.4 + best_score * 0.05)
    reason = f"Eşleşen keywordler: {best_match}" if best_match else "Kategori eşleşmesi"
    if confidence < 0.5:
        reason += " — düşük confidence, manual review önerilir"
    return best_cat, confidence, reason
