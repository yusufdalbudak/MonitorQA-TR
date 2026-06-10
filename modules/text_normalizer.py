"""Turkish-aware text normalization for MonitorQA TR."""

from __future__ import annotations

import re
import unicodedata
from typing import Optional

from bs4 import BeautifulSoup

from modules.models import NormalizedText

URL_PATTERN = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
MENTION_PATTERN = re.compile(r"@\w+", re.UNICODE)
HASHTAG_PATTERN = re.compile(r"#(\w+)", re.UNICODE)
WHITESPACE_PATTERN = re.compile(r"\s+")
EMOJI_PATTERN = re.compile(
    "["
    "\U0001F600-\U0001F64F"
    "\U0001F300-\U0001F5FF"
    "\U0001F680-\U0001F6FF"
    "\U0001F1E0-\U0001F1FF"
    "\U00002702-\U000027B0"
    "\U000024C2-\U0001F251"
    "]+",
    flags=re.UNICODE,
)

UNACCENT_MAP = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "I": "i",
        "İ": "i",
        "i": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
    }
)

TURKISH_LOWER_MAP = str.maketrans({"I": "ı", "İ": "i"})


def turkish_lower(text: str) -> str:
    """Locale-safe Turkish lowercase preserving dotless/dotful i rules."""
    return text.translate(TURKISH_LOWER_MAP).casefold()


def strip_html(text: str) -> str:
    if not text or "<" not in text:
        return text or ""
    soup = BeautifulSoup(text, "html.parser")
    return soup.get_text(separator=" ", strip=True)


def unaccent(text: str) -> str:
    return text.translate(UNACCENT_MAP)


def extract_emoji_features(text: str) -> dict:
    emojis = EMOJI_PATTERN.findall(text or "")
    positive_emojis = {"😊", "👍", "❤️", "🎉", "✅"}
    negative_emojis = {"😡", "👎", "💔", "😤", "⚠️"}
    pos = sum(1 for e in emojis if e in positive_emojis)
    neg = sum(1 for e in emojis if e in negative_emojis)
    return {"count": len(emojis), "positive": pos, "negative": neg, "items": emojis[:10]}


def normalize_text(text: Optional[str], *, strip_emoji: bool = False) -> NormalizedText:
    original = text or ""
    if not original.strip():
        return NormalizedText(
            original=original,
            normalized_content="",
            unaccented_content="",
            emoji_features={},
        )

    emoji_features = extract_emoji_features(original)
    cleaned = strip_html(original)
    cleaned = unicodedata.normalize("NFKC", cleaned)
    cleaned = URL_PATTERN.sub(" ", cleaned)
    cleaned = MENTION_PATTERN.sub(" ", cleaned)
    cleaned = HASHTAG_PATTERN.sub(r"\1", cleaned)

    if strip_emoji:
        cleaned = EMOJI_PATTERN.sub(" ", cleaned)

    cleaned = WHITESPACE_PATTERN.sub(" ", cleaned).strip()
    normalized = turkish_lower(cleaned)
    unaccented = unaccent(normalized)

    return NormalizedText(
        original=original,
        normalized_content=normalized,
        unaccented_content=unaccented,
        emoji_features=emoji_features,
    )


def keyword_in_text(keyword: str, normalized: str, unaccented: str) -> bool:
    """Check if keyword matches text (supports trailing wildcard)."""
    kw = keyword.strip().casefold()
    kw_unacc = unaccent(kw)
    if kw.endswith("*"):
        prefix = kw_unacc[:-1]
        return prefix in unaccented.split() or any(
            w.startswith(prefix) for w in unaccented.split()
        ) or prefix in unaccented
    if " " in kw:
        return kw_unacc in unaccented
    return kw_unacc in unaccented.split() or kw_unacc in unaccented


def find_matching_keywords(
    keywords: list[str], normalized: str, unaccented: str
) -> list[str]:
    return [kw for kw in keywords if keyword_in_text(kw, normalized, unaccented)]
