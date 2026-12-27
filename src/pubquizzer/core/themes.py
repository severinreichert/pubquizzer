"""Pastel theme presets and presenter presentation styles (step 6, 6.1).

Pure logic, no Qt imports (7.1). A preset is a named pastel palette - just
three colours, so it maps directly onto :class:`~pubquizzer.core.models.RoundTheme`
and the quiz file format stays unchanged and hand-editable (D24). The UI
translates the preset ids via the ``tr()`` layer (D17).

Presentation styles describe how the presenter lays out a question. They are
a runtime choice stored in the app settings (step 6 decision), never inside
the quiz file.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import RoundTheme


@dataclass(frozen=True, slots=True)
class ThemePreset:
    """One named pastel palette (background / foreground / accent)."""

    id: str
    name: str  # English source string; the UI translates it with tr()
    background: str
    foreground: str
    accent: str

    def to_theme(self) -> RoundTheme:
        """A :class:`RoundTheme` carrying exactly the preset's colours."""
        return RoundTheme(
            background=self.background,
            foreground=self.foreground,
            accent=self.accent,
        )

    def matches(self, background: str, foreground: str, accent: str) -> bool:
        """True when the three colours equal the preset's (case-insensitive)."""
        return (
            background.strip().upper() == self.background
            and foreground.strip().upper() == self.foreground
            and accent.strip().upper() == self.accent
        )


#: the curated pastel palettes; ids are stable and part of the UI contract
PRESETS: tuple[ThemePreset, ...] = (
    ThemePreset("cream-mint", "Cream & Mint", "#FDF6EC", "#3B3B3B", "#A8D5BA"),
    ThemePreset("blush", "Blush", "#FDEEF0", "#4A3B40", "#F2B8C6"),
    ThemePreset("sky", "Sky", "#EAF3FB", "#33414D", "#A9CCE8"),
    ThemePreset("lavender", "Lavender", "#F1EDF9", "#413A4D", "#C7B8E6"),
    ThemePreset("sage", "Sage", "#F0F5EC", "#3C463A", "#B8D0A8"),
    ThemePreset("slate", "Slate", "#3A3F4A", "#E8EAEF", "#8FA8C8"),
)


def get_preset(preset_id: str) -> ThemePreset | None:
    """The preset with this id, or None for unknown ids."""
    for preset in PRESETS:
        if preset.id == preset_id:
            return preset
    return None


def find_preset(background: str, foreground: str, accent: str) -> ThemePreset | None:
    """The preset matching these exact colours, else None (custom themes)."""
    for preset in PRESETS:
        if preset.matches(background, foreground, accent):
            return preset
    return None


# --------------------------------------------------------------------------
# presentation styles (presenter runtime options)
# --------------------------------------------------------------------------

#: layout styles of the presenter window; the UI implements each id
STYLES: tuple[str, ...] = ("classic", "grid", "compact")
DEFAULT_STYLE = "classic"

#: English source strings for the style names (translated via tr())
STYLE_NAMES: dict[str, str] = {
    "classic": "Classic",
    "grid": "Grid",
    "compact": "Compact",
}

#: allowed base font sizes of the presenter, in points
FONT_SIZES: tuple[int, ...] = (14, 16, 18, 20, 24, 28, 32, 40)
DEFAULT_FONT_PT = 20


def check_style(style: str) -> str:
    """``style`` if known, otherwise the default (never raises)."""
    return style if style in STYLES else DEFAULT_STYLE


def check_font_pt(value: object) -> int:
    """Clamp ``value`` to the nearest allowed font size (never raises).

    ``OverflowError`` is covered too: Python's ``json`` accepts the bare
    literal ``Infinity``, and ``int(inf)`` raises that instead of
    ``ValueError`` (step 6 audit F1).
    """
    try:
        points = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_FONT_PT
    return min(FONT_SIZES, key=lambda size: (abs(size - points), size))


def readable_on(hex_color: str) -> str:
    """Black or white text colour with the best contrast on ``hex_color``.

    Controls painted directly on an accent colour (presenter buttons and
    combos) need this: light text on the mid-blue Slate accent failed WCAG
    at ~2:1 (step 6 audit F2). Uses the WCAG relative-luminance threshold;
    unparseable colours fall back to black text.
    """
    try:
        digits = hex_color.strip().lstrip("#")
        channels = [int(digits[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    except (AttributeError, ValueError):
        return "#000000"
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    luminance = 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    return "#FFFFFF" if luminance < 0.179 else "#000000"
