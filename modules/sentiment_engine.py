"""Turkish sentiment analysis — rule-based with optional HF/Ollama."""

from __future__ import annotations

import re
from typing import Optional

import requests

from modules.models import SentimentLabel, SentimentResult
from modules.text_normalizer import normalize_text, unaccent
from modules.utils import get_setting, load_yaml, normalize_sentiment_label

NEGATION_PATTERNS = [
    re.compile(r"\b(\w+)\s+değil\b", re.UNICODE),
    re.compile(r"\bdeğilim\b", re.UNICODE),
    re.compile(r"\bdeğildi\b", re.UNICODE),
]
NEGATIVE_CONTEXT_WORDS = [
    "bekledik", "dakika", "sıra", "kasa", "bitik", "pahalı", "eksik", "şikayet",
    "yavaş", "bozuk", "mağdur",
]
_hf_pipeline = None


def _load_word_lists() -> tuple[list[str], list[str]]:
    pos = load_yaml("turkish_positive_words.yaml").get("words", [])
    neg = load_yaml("turkish_negative_words.yaml").get("words", [])
    return pos, neg


def _strip_negated_phrases(unaccented: str) -> str:
    """Remove negated adjectives before word-list scoring."""
    text = unaccented
    for pat in NEGATION_PATTERNS:
        text = pat.sub("", text)
    text = re.sub(r"\b(kotu|iyi|berbat|rezalet|memnun)\s+degil\b", "", text)
    text = re.sub(r"\bdegil(im|di)?\b", "", text)
    return text


def _count_hits(words: list[str], unaccented: str) -> list[str]:
    cleaned = _strip_negated_phrases(unaccented)
    hits = []
    for w in words:
        w_norm = w.casefold()
        w_unacc = unaccent(w_norm)
        if w_unacc in cleaned or w_unacc in cleaned.split():
            hits.append(w)
        elif " " in w_unacc and w_unacc in cleaned:
            hits.append(w)
    return hits


def _apply_negation(unaccented: str, neg_score: int, pos_score: int) -> tuple[int, int, list[str]]:
    reasons = []
    for pat in NEGATION_PATTERNS:
        if pat.search(unaccented):
            neg_score += 2
            pos_score = max(0, pos_score - 2)
            reasons.append("Olumsuzluk (negation) tespit edildi")
    if "memnun değil" in unaccented or "iyi değil" in unaccented:
        neg_score += 3
        reasons.append("'memnun değil' / 'iyi değil' ifadesi")
    if "kötü değil" in unaccented:
        neg_score = max(0, neg_score - 2)
        reasons.append("'kötü değil' — negatif skor düşürüldü")
    return neg_score, pos_score, reasons


def _check_irony(pos_hits: list[str], unaccented: str) -> bool:
    if not pos_hits:
        return False
    neg_ctx = _count_hits(NEGATIVE_CONTEXT_WORDS, unaccented)
    return bool(neg_ctx)


def analyze_sentiment_rules(text: str) -> SentimentResult:
    norm = normalize_text(text)
    pos_words, neg_words = _load_word_lists()
    pos_hits = _count_hits(pos_words, norm.unaccented_content)
    neg_hits = _count_hits(neg_words, norm.unaccented_content)

    pos_score = len(pos_hits) * 2
    neg_score = len(neg_hits) * 2
    reasons: list[str] = []

    if pos_hits:
        reasons.append(f"Pozitif sinyaller: {', '.join(pos_hits[:5])}")
    if neg_hits:
        reasons.append(f"Negatif sinyaller: {', '.join(neg_hits[:5])}")

    neg_score, pos_score, neg_reasons = _apply_negation(
        norm.unaccented_content, neg_score, pos_score
    )
    reasons.extend(neg_reasons)

    emoji = norm.emoji_features
    if emoji.get("negative", 0) > emoji.get("positive", 0):
        neg_score += 1
        reasons.append("Negatif emoji sinyali")

    irony = _check_irony(pos_hits, norm.unaccented_content)
    if irony and pos_hits:
        return SentimentResult(
            label=SentimentLabel.BELIRSIZ,
            confidence=0.45,
            reason="İroni riski: pozitif kelime + negatif bağlam — "
            + "; ".join(reasons),
            needs_manual_review=True,
        )

    total = pos_score + neg_score
    if total == 0:
        return SentimentResult(
            label=SentimentLabel.NOTR,
            confidence=0.5,
            reason="Belirgin sentiment sinyali bulunamadı",
        )

    if neg_score > pos_score:
        conf = min(0.95, 0.5 + (neg_score - pos_score) * 0.08)
        return SentimentResult(
            label=SentimentLabel.NEGATIF,
            confidence=conf,
            reason="; ".join(reasons) or "Negatif ağırlıklı",
            needs_manual_review=conf < 0.6,
        )
    if pos_score > neg_score:
        conf = min(0.95, 0.5 + (pos_score - neg_score) * 0.08)
        return SentimentResult(
            label=SentimentLabel.POZITIF,
            confidence=conf,
            reason="; ".join(reasons) or "Pozitif ağırlıklı",
            needs_manual_review=conf < 0.6,
        )
    return SentimentResult(
        label=SentimentLabel.NOTR,
        confidence=0.55,
        reason="; ".join(reasons) or "Dengeli sinyaller",
    )


def analyze_sentiment_hf(text: str) -> Optional[SentimentResult]:
    global _hf_pipeline
    if get_setting("hf_sentiment_enabled", "false").lower() != "true":
        return None
    try:
        if _hf_pipeline is None:
            from transformers import pipeline

            model_path = get_setting(
                "hf_model_path", "savasy/bert-base-turkish-sentiment-cased"
            )
            _hf_pipeline = pipeline(
                "sentiment-analysis", model=model_path, tokenizer=model_path
            )
        result = _hf_pipeline(text[:512])[0]
        label_raw = result["label"].lower()
        score = float(result["score"])
        label_map = {
            "positive": SentimentLabel.POZITIF,
            "negative": SentimentLabel.NEGATIF,
            "neutral": SentimentLabel.NOTR,
        }
        label = label_map.get(label_raw, SentimentLabel.BELIRSIZ)
        return SentimentResult(
            label=label,
            confidence=score,
            reason=f"Hugging Face model: {result['label']} ({score:.2f})",
        )
    except Exception:
        return None


def analyze_sentiment_ollama(text: str) -> Optional[SentimentResult]:
    if get_setting("ollama_enabled", "false").lower() != "true":
        return None
    base = get_setting("ollama_base_url", "http://localhost:11434")
    model = get_setting("ollama_model", "llama3.1:8b")
    prompt = (
        f"Aşağıdaki Türkçe metnin sentimentini yalnızca şu etiketlerden biriyle "
        f"cevapla: pozitif, negatif, nötr, belirsiz.\n\nMetin: {text[:500]}"
    )
    try:
        resp = requests.post(
            f"{base}/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
            timeout=30,
        )
        resp.raise_for_status()
        answer = resp.json().get("response", "").strip().lower()
        for label in SentimentLabel:
            if label.value in answer:
                return SentimentResult(
                    label=label,
                    confidence=0.65,
                    reason=f"Ollama ({model}): {answer[:100]}",
                )
    except Exception:
        pass
    return None


def analyze_sentiment(text: str) -> SentimentResult:
    hf = analyze_sentiment_hf(text)
    if hf and hf.confidence >= 0.7:
        return hf
    ollama = analyze_sentiment_ollama(text)
    if ollama:
        return ollama
    rules = analyze_sentiment_rules(text)
    if hf and rules.confidence < hf.confidence:
        return hf
    return rules


def compare_sentiments(
    talkwalker_sentiment: Optional[str],
    local_result: SentimentResult,
) -> dict:
    tw = normalize_sentiment_label(talkwalker_sentiment)
    local = local_result.label.value
    conflict = False
    if tw and tw in ("pozitif", "negatif", "nötr") and local in ("pozitif", "negatif", "nötr"):
        if tw != local:
            conflict = True

    final = local
    needs_review = local_result.needs_manual_review or conflict
    if conflict:
        final = None

    return {
        "talkwalker_sentiment": tw,
        "local_sentiment": local,
        "final_sentiment": final,
        "confidence": local_result.confidence,
        "reason": local_result.reason,
        "conflict": conflict,
        "needs_manual_review": needs_review,
    }
