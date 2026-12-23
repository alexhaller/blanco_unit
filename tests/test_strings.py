"""Tests for the translation files of the Blanco Unit integration."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "blanco_unit_ha"
PLACEHOLDER = re.compile(r"{\w+}")


def test_strings_match_the_english_translation() -> None:
    """strings.json is the source, translations/en.json its copy."""
    strings = (INTEGRATION / "strings.json").read_text(encoding="utf-8")
    english = (INTEGRATION / "translations" / "en.json").read_text(encoding="utf-8")

    assert strings == english


def _leaves(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Flatten a translation file to dotted key -> text."""
    result: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            result |= _leaves(value, f"{prefix}{key}.")
        else:
            result[f"{prefix}{key}"] = value
    return result


def test_german_translation_matches_the_english_one() -> None:
    """translations/de.json has the same keys and the same placeholders."""
    english, german = (
        _leaves(
            json.loads(
                (INTEGRATION / "translations" / name).read_text(encoding="utf-8")
            )
        )
        for name in ("en.json", "de.json")
    )

    assert german.keys() == english.keys()
    for key, text in english.items():
        assert sorted(set(PLACEHOLDER.findall(german[key]))) == sorted(
            set(PLACEHOLDER.findall(text))
        ), key
