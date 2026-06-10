"""Tests for relevance_scorer."""

import pytest

from modules.relevance_scorer import score_relevance


INCLUDE = ["carrefoursa", "carrefour"]
EXCLUDE = ["paris", "france"]
EXCEPTION = ["türkiye", "istanbul", "mağaza"]


def test_high_relevance_local():
    result = score_relevance(
        "CarrefourSA İstanbul mağazasında indirim var",
        INCLUDE, EXCLUDE, EXCEPTION,
    )
    assert result.score >= 40


def test_low_relevance_foreign():
    result = score_relevance(
        "Carrefour Paris yeni mağaza açtı France",
        INCLUDE, EXCLUDE, EXCEPTION,
    )
    assert result.score < 70


def test_score_bounds():
    result = score_relevance("test", INCLUDE, EXCLUDE, EXCEPTION)
    assert 0 <= result.score <= 100
