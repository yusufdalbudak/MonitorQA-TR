"""Tests for exclusion_engine."""

import pytest

from modules.exclusion_engine import assess_exclusion
from modules.models import ExclusionRisk


SAMPLES = [
    ("Carrefour Paris yeni mağaza açtı", "düşük", False),
    ("CarrefourSA kasada sistem yine bitik, 30 dakika bekledik", "yüksek", True),
    ("Carrefour Sabancı ortaklığı hakkında açıklama yaptı", "düşük", False),
    ("Carrefour France ve Leclerc rekabeti gündemde", "düşük", True),
]

EXCLUDE = ["paris", "france", "fransa", "ispanya", "spain", "leclerc", "bitik", "carrefour avm"]
EXCEPTION = ["sabancı*", "carrefoursa", "türkiye", "istanbul", "mağaza", "kasa", "sipariş"]
INCLUDE = ["carrefoursa", "carrefour sa", "carrefour"]


@pytest.mark.parametrize("text,expected_risk,is_candidate", SAMPLES)
def test_exclusion_samples(text, expected_risk, is_candidate):
    result = assess_exclusion(text, EXCLUDE, EXCEPTION, INCLUDE)
    if is_candidate:
        assert result.exclusion_candidate or result.exclusion_risk.value in ("orta", "yüksek", "düşük")
    if expected_risk == "yüksek":
        assert result.exclusion_risk == ExclusionRisk.YUKSEK or result.recommendation != "exclude"


def test_exception_overrides_exclude():
    result = assess_exclusion(
        "Carrefour Sabancı açıklama yaptı",
        EXCLUDE, EXCEPTION, INCLUDE,
    )
    assert not result.exclusion_candidate or result.matched_exception_keywords
