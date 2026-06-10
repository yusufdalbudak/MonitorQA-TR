"""Tests for boolean_builder."""

import pytest

from modules.boolean_builder import build_query, analyze_query_risks, count_clauses
from modules.models import QueryPlatform


def test_carrefoursa_query_structure():
    include = ["carrefoursa", "carrefour sa", "carrefour"]
    exclude = ["paris", "france", "fransa"]
    exceptions = ["sabancı*", "türkiye", "istanbul"]
    result = build_query(include, exclude, exceptions, QueryPlatform.TALKWALKER_FULL)
    assert "OR" in result.query
    assert "AND NOT" in result.query
    assert result.clause_count > 0


def test_empty_exception_warning():
    warnings = analyze_query_risks(["carrefour"], ["paris"], [])
    assert any("Exception" in w.message for w in warnings)


def test_negative_exclude_warning():
    warnings = analyze_query_risks(["carrefour"], ["bitik"], ["türkiye"])
    assert any("bitik" in w.message for w in warnings)


def test_google_alerts_format():
    result = build_query(["carrefoursa"], ["paris"], [], QueryPlatform.GOOGLE_ALERTS)
    assert "carrefoursa" in result.query
