"""Tests for core.themes: pastel presets and presentation styles (step 6)."""

from __future__ import annotations

import pytest

from pubquizzer.core.models import RoundTheme
from pubquizzer.core.themes import (
    DEFAULT_FONT_PT,
    DEFAULT_STYLE,
    FONT_SIZES,
    PRESETS,
    STYLE_NAMES,
    STYLES,
    check_font_pt,
    check_style,
    find_preset,
    get_preset,
    readable_on,
)


def test_presets_have_unique_ids_and_valid_themes():
    ids = [preset.id for preset in PRESETS]
    assert len(ids) == len(set(ids))
    for preset in PRESETS:
        theme = preset.to_theme()
        assert isinstance(theme, RoundTheme)
        assert theme.background and theme.foreground and theme.accent
        assert theme.is_empty() is False


def test_get_preset_round_trip():
    for preset in PRESETS:
        assert get_preset(preset.id) is preset
    assert get_preset("does-not-exist") is None


def test_find_preset_matches_colours_case_insensitively():
    preset = get_preset("sky")
    assert preset is not None
    assert find_preset(preset.background, preset.foreground, preset.accent) is preset
    assert find_preset(preset.background.lower(), " #33414D ", preset.accent) is preset
    # custom colours match nothing
    assert find_preset("#123456", "#654321", "#ABCDEF") is None


def test_presets_map_onto_round_themes_and_resolve():
    preset = get_preset("blush")
    assert preset is not None
    theme = preset.to_theme()
    # a round inheriting from a quiz themed with the preset keeps its colours
    resolved = RoundTheme().resolve(theme)
    assert resolved.background == preset.background
    assert resolved.accent == preset.accent


def test_style_names_cover_all_styles():
    assert set(STYLE_NAMES) == set(STYLES)
    assert DEFAULT_STYLE in STYLES


def test_check_style_falls_back():
    assert check_style("grid") == "grid"
    assert check_style("bogus") == DEFAULT_STYLE
    assert check_style("") == DEFAULT_STYLE


def test_check_font_pt_clamps_to_nearest_allowed():
    assert check_font_pt(24) == 24
    assert check_font_pt(21) in FONT_SIZES  # nearest allowed size
    assert check_font_pt(1) == FONT_SIZES[0]
    assert check_font_pt(9999) == FONT_SIZES[-1]
    assert check_font_pt(None) == DEFAULT_FONT_PT
    assert check_font_pt("nonsense") == DEFAULT_FONT_PT


@pytest.mark.parametrize("value", [None, "x", 3.7, object()])
def test_check_font_pt_never_raises(value):
    assert check_font_pt(value) in FONT_SIZES


def test_check_font_pt_survives_infinity():
    # audit F1: json accepts the literal `Infinity`, and int(inf) raises
    # OverflowError rather than ValueError
    assert check_font_pt(float("inf")) == DEFAULT_FONT_PT
    assert check_font_pt(float("-inf")) == DEFAULT_FONT_PT


def test_readable_on_picks_contrasting_text():
    # audit F2: light text on the mid-blue Slate accent failed WCAG (~2:1),
    # so controls on an accent need a luminance-based text colour
    assert readable_on("#8FA8C8") == "#000000"  # slate accent: dark text wins
    assert readable_on("#A8D5BA") == "#000000"  # mint accent: dark text
    assert readable_on("#3A3F4A") == "#FFFFFF"  # dark background: light text
    assert readable_on("nonsense") == "#000000"  # unparseable: safe default
