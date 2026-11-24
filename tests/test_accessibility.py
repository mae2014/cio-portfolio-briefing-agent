"""Text colour tokens of the interface meet WCAG 2.1 AA (4.5:1) on every surface they are used on."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

SHELL = Path(__file__).resolve().parents[1] / "frontend" / "src" / "shell.html"
ROOT_BLOCK = re.search(r":root\{(.*?)\n\}", SHELL.read_text(encoding="utf-8"), re.S).group(1)
TOKENS = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", ROOT_BLOCK))

SURFACES = ["canvas", "surface", "raised", "hover"]
TEXT_TOKENS = ["ink", "ink-2", "ink-3", "ink-4", "crit", "warn", "ok", "info"]
PAPER_TEXT = {"paper-ink": None, "paper-mute": None, "paper p-crit": "#a3402d", "paper p-warn": "#8b5c14"}


def luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("text", TEXT_TOKENS)
@pytest.mark.parametrize("surface", SURFACES)
def test_text_meets_aa(text, surface):
    assert contrast(TOKENS[text], TOKENS[surface]) >= 4.5, (text, surface)


@pytest.mark.parametrize("text", PAPER_TEXT)
def test_briefing_paper_text_meets_aa(text):
    colour = PAPER_TEXT[text] or TOKENS[text]
    assert contrast(colour, TOKENS["paper"]) >= 4.5, text


def test_text_hierarchy_is_preserved():
    assert luminance(TOKENS["ink"]) < luminance(TOKENS["ink-2"]) < luminance(TOKENS["ink-3"]) < luminance(TOKENS["ink-4"])


@pytest.mark.parametrize("text", ["on-accent", "on-accent-2"])
def test_text_on_the_accent_panel_meets_aa(text):
    assert contrast(TOKENS[text], TOKENS["accent"]) >= 4.5
