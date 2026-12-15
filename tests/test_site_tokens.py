"""Tests for the design tokens: WCAG 2.2 AA contrast in both themes, and the fonts."""

from pathlib import Path

import pytest

from gaugewatch.site.build import ASSETS
from gaugewatch.site.tokens import (
    AA_MINIMUM,
    CONTRAST_PAIRS,
    DARK,
    FONT_FACES,
    HEALTH_STATES,
    LIGHT,
    THEMES,
    contrast_ratio,
    relative_luminance,
)

FONTS = Path(str(ASSETS)) / "fonts"


def test_contrast_ratio_matches_the_wcag_extremes() -> None:
    assert relative_luminance("#000000") == 0
    assert relative_luminance("#FFFFFF") == pytest.approx(1)
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21)
    assert contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1)


def test_contrast_ratio_matches_a_known_value() -> None:
    # #767676 on white is the classic "just passes 4.5:1" grey.
    assert contrast_ratio("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize(
    ("foreground", "background", "kind"),
    CONTRAST_PAIRS,
    ids=[f"{f}-on-{b}" for f, b, _ in CONTRAST_PAIRS],
)
def test_every_colour_pair_meets_wcag_aa(
    theme: str, foreground: str, background: str, kind: str
) -> None:
    colours = THEMES[theme]
    ratio = contrast_ratio(colours[foreground], colours[background])
    assert ratio >= AA_MINIMUM[kind], f"{ratio:.2f}:1 in {theme}"  # type: ignore[index]


def test_both_themes_define_the_same_tokens_as_hex_colours() -> None:
    assert LIGHT.keys() == DARK.keys()
    for theme in THEMES.values():
        for colour in theme.values():
            assert len(colour) == 7
            int(colour.removeprefix("#"), 16)


def test_pairs_name_real_tokens_and_cover_every_health_state() -> None:
    for foreground, background, kind in CONTRAST_PAIRS:
        assert foreground in LIGHT
        assert background in LIGHT
        assert kind in AA_MINIMUM
    for state in HEALTH_STATES:
        assert (state, "bg", "text") in CONTRAST_PAIRS


def test_fonts_are_self_hosted_within_budget_with_their_licences() -> None:
    families = {family for family, _, _ in FONT_FACES}
    assert len(families) <= 2
    files = [FONTS / file for _, file, _ in FONT_FACES]
    assert len(files) <= 4
    assert all(f.is_file() and f.read_bytes()[:4] == b"wOF2" for f in files)
    assert sum(f.stat().st_size for f in files) < 400 * 1024
    assert sorted(p.name for p in FONTS.glob("*.woff2")) == sorted(
        f.name for f in files
    )
    for licence in ("SourceSerif4-LICENSE.txt", "Inter-LICENSE.txt"):
        assert "SIL Open Font License" in (FONTS / licence).read_text()
