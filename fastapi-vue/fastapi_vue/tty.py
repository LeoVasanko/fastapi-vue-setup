"""Terminal color detection, ANSI helpers, and display width calculation."""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from contextlib import suppress
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import io

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;:]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    """Remove ANSI escape codes from text."""
    return ANSI_ESCAPE_RE.sub("", text)


def use_color(stream: io.TextIOBase = sys.stderr) -> bool:
    """Test if the stream supports color codes."""
    if os.environ.get("NO_COLOR"):  # Non empty means no (no-color.org)
        return False
    if os.environ.get("FORCE_COLOR", "") not in {"", "0"}:  # force-color.org, node
        return True
    if hasattr(stream, "isatty") and stream.isatty():
        return True
    with suppress(KeyError, ValueError, OSError):  # Journald does color (-ocat)
        dev, ino = map(int, os.environ["JOURNAL_STREAM"].split(":", 1))
        st = os.fstat(stream.fileno())
        return st.st_dev == dev and st.st_ino == ino
    return False


def _is_wide(char: str) -> bool:
    """Return True for characters rendered as two terminal columns."""
    return unicodedata.east_asian_width(char) in {"F", "W"}


def display_width(text: str) -> int:
    """Calculate the display width of a string in terminal columns.

    ANSI escape codes are ignored. East Asian F/W characters and emoji
    presentation sequences count as two columns. Other symbols default to
    one column, while combining marks and format characters count as zero.
    """
    plain = ANSI_ESCAPE_RE.sub("", text)
    width = 0
    narrow_emoji = False
    for char in plain:
        if char == "\ufe0f":
            if narrow_emoji:
                width += 1
            narrow_emoji = False
            continue
        category = unicodedata.category(char)
        if category in {"Mn", "Mc", "Me", "Cf"}:
            continue
        char_width = 2 if _is_wide(char) else 1
        width += char_width
        narrow_emoji = char_width == 1 and category == "So"
    return width


def pad_display(text: str, width: int) -> str:
    """Pad text with trailing spaces to the given display width (no truncation)."""
    return text + " " * max(width - display_width(text), 0)
