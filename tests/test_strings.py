"""Tests for the translation files of the Blanco Unit integration."""

from __future__ import annotations

from pathlib import Path

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "blanco_unit_ha"


def test_strings_match_the_english_translation() -> None:
    """strings.json is the source, translations/en.json its copy."""
    strings = (INTEGRATION / "strings.json").read_text(encoding="utf-8")
    english = (INTEGRATION / "translations" / "en.json").read_text(encoding="utf-8")

    assert strings == english
