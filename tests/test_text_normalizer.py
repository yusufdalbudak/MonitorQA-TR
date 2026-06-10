"""Tests for text_normalizer."""

import pytest

from modules.text_normalizer import normalize_text, keyword_in_text, unaccent


def test_turkish_characters_preserved():
    result = normalize_text("CarrefourSA mağazasında İndirim var")
    assert "mağazasında" in result.normalized_content or "mağaza" in result.normalized_content
    assert "indirim" in result.normalized_content


def test_unaccent():
    assert unaccent("ışığı") == "isigi"
    assert unaccent("Çğüöş") == "cguos"


def test_html_strip():
    result = normalize_text("<p>Merhaba <b>dünya</b></p>")
    assert "<" not in result.normalized_content
    assert "merhaba" in result.normalized_content


def test_wildcard_keyword():
    norm = normalize_text("Romanya haberleri")
    assert keyword_in_text("roma*", norm.normalized_content, norm.unaccented_content)


def test_empty_text():
    result = normalize_text("")
    assert result.normalized_content == ""
