"""Tests for terminal display width calculation."""

import pytest
from fastapi_vue.tty import display_width, pad_display


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("plain", 5),
        ("界", 2),
        ("e\u0301", 1),
        ("🛰", 1),
        ("❤", 1),
        ("⚙", 1),
        ("⚠", 1),
        ("©", 1),
        ("😀", 2),
        ("🚀", 2),
        ("\x1b[31m🛰\x1b[0m", 1),
    ],
)
def test_display_width(text: str, expected: int) -> None:
    """Measure plain text, wide characters, and bare symbols."""
    assert display_width(text) == expected


@pytest.mark.parametrize("text", ["🛰\ufe0f", "⚠\ufe0f"])
def test_emoji_presentation_sequences(text: str) -> None:
    """Count emoji presentation as two columns; terminal support varies."""
    assert display_width(text) == 2


def test_pad_display_uses_display_width() -> None:
    """Pad a bare symbol to its measured width."""
    assert pad_display("🛰", 3) == "🛰  "
