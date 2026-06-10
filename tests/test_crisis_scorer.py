"""Tests for crisis_scorer."""

import pytest

from modules.crisis_scorer import score_crisis


def test_risk_keyword_boost():
    result = score_crisis("CarrefourSA boykot çağrısı yapıldı", sentiment="negatif")
    assert result.score >= 30


def test_low_crisis():
    result = score_crisis("CarrefourSA indirim kampanyası güzel")
    assert result.level == "düşük"


def test_high_engagement():
    result = score_crisis("Skandal iddiası", sentiment="negatif", engagement=5000)
    assert result.score > 20
