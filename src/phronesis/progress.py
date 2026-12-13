"""A one-line progress display on a stream (SPEC items 3.13.2, 3.13.3).

Standard library only. The line is redrawn in place with a carriage
return, never with ANSI codes, and cut to the terminal width.
"""
from __future__ import annotations

import shutil
import sys
import time
from collections.abc import Callable
from typing import TextIO

BAR_WIDTH = 20
REDRAW_SECONDS = 0.1


class Progress:
    """One phase at a time: start, advance per item, finish."""

    def __init__(self, stream: TextIO, enabled: bool,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._stream = stream
        self._enabled = enabled
        self._clock = clock
        self._phase = ""
        self._total = 0
        self._done = 0
        self._drawn = 0  # width of the line on screen; 0 when none
        self._last_draw = 0.0

    def start(self, phase: str, total: int) -> None:
        """Begin a phase at 0/total and draw it at once."""
        self._phase, self._total, self._done = phase, total, 0
        self._draw("")

    def advance(self, item: str) -> None:
        """Count one more done; redraw unless drawn under 0.1 s ago."""
        self._done += 1
        if self._drawn and self._clock() - self._last_draw < REDRAW_SECONDS:
            return
        self._draw(item)

    def clear(self) -> None:
        """Erase the line if drawn; the next advance draws again."""
        if self._drawn:
            self._stream.write("\r" + " " * self._drawn + "\r")
            self._stream.flush()
            self._drawn = 0

    def finish(self) -> None:
        """Erase the line and end the phase."""
        self.clear()
        self._phase = ""

    def _draw(self, item: str) -> None:
        if not self._enabled:
            return
        filled = BAR_WIDTH * self._done // self._total if self._total else BAR_WIDTH
        line = (f"{self._phase} [{'#' * filled}{'-' * (BAR_WIDTH - filled)}] "
                f"{self._done}/{self._total}")
        if item:
            line += f" {item}"
        line = line[:max(shutil.get_terminal_size().columns - 1, 1)]
        self._stream.write("\r" + line.ljust(self._drawn))  # blank a longer old line
        self._stream.flush()
        self._drawn = len(line)
        self._last_draw = self._clock()


def disabled() -> Progress:
    """A Progress that never writes: the default for callers with no display."""
    return Progress(sys.stderr, False)
