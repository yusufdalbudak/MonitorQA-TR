"""Tests for sentiment_engine."""

import pytest

from modules.models import SentimentLabel
from modules.sentiment_engine import analyze_sentiment_rules, compare_sentiments


def test_negative_sentiment():
    result = analyze_sentiment_rules("CarrefourSA kasada sistem yine bitik, 30 dakika bekledik")
    assert result.label == SentimentLabel.NEGATIF


def test_positive_sentiment():
    result = analyze_sentiment_rules("CarrefourSA personeli çok yardımcı oldu teşekkürler")
    assert result.label == SentimentLabel.POZITIF


def test_negation():
    result = analyze_sentiment_rules("Ürün kötü değil aslında fena değil")
    assert result.label in (SentimentLabel.NOTR, SentimentLabel.POZITIF, SentimentLabel.BELIRSIZ)


def test_irony():
    result = analyze_sentiment_rules("Harika hizmet, kasada 40 dakika bekledik")
    assert result.label in (SentimentLabel.BELIRSIZ, SentimentLabel.NEGATIF)
    assert result.needs_manual_review or result.label == SentimentLabel.BELIRSIZ


def test_sentiment_conflict():
    local = analyze_sentiment_rules("Berbat bir deneyim")
    cmp = compare_sentiments("pozitif", local)
    assert cmp["conflict"] is True
