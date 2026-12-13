"""The stderr progress line (SPEC items 3.13.2, 3.13.3)."""
import io
import os

import pytest

from phronesis import progress


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture(autouse=True)
def wide_terminal(monkeypatch):
    monkeypatch.setattr(progress.shutil, "get_terminal_size",
                        lambda *a, **k: os.terminal_size((80, 24)))


def make(clock, enabled=True):
    stream = io.StringIO()
    return progress.Progress(stream, enabled, clock), stream


def test_start_draws_the_line_at_zero(clock):
    bar, stream = make(clock)
    bar.start("reading sources", 2)
    assert stream.getvalue() == "\rreading sources [--------------------] 0/2"


def test_advance_shows_the_bar_count_and_item(clock):
    bar, stream = make(clock)
    bar.start("reading sources", 2)
    clock.now += 1
    bar.advance("phronesis")
    assert stream.getvalue().endswith(
        "\rreading sources [##########----------] 1/2 phronesis")


def test_advance_within_a_tenth_of_a_second_is_not_redrawn(clock):
    bar, stream = make(clock)
    bar.start("fetching skills", 3)
    clock.now += 0.05
    bar.advance("a")
    assert stream.getvalue().count("\r") == 1
    clock.now += 0.1
    bar.advance("b")
    assert stream.getvalue().count("\r") == 2
    assert stream.getvalue().endswith("2/3 b")


def test_finish_erases_the_line(clock):
    bar, stream = make(clock)
    bar.start("fetching skills", 1)
    drawn = len("fetching skills [--------------------] 0/1")
    bar.finish()
    assert stream.getvalue().endswith("\r" + " " * drawn + "\r")


def test_clear_erases_and_the_next_advance_draws_at_once(clock):
    bar, stream = make(clock)
    bar.start("fetching skills", 3)
    bar.clear()
    before = stream.getvalue()
    bar.advance("a")  # same instant: only a cleared line forces the draw
    assert stream.getvalue() != before
    assert stream.getvalue().endswith("1/3 a")


def test_clear_without_a_drawn_line_writes_nothing(clock):
    bar, stream = make(clock)
    bar.clear()
    bar.start("x", 1)
    bar.finish()
    after = stream.getvalue()
    bar.clear()
    bar.finish()
    assert stream.getvalue() == after


def test_a_long_line_is_cut_to_the_terminal_width(clock, monkeypatch):
    monkeypatch.setattr(progress.shutil, "get_terminal_size",
                        lambda *a, **k: os.terminal_size((30, 24)))
    bar, stream = make(clock)
    bar.start("fetching skills", 3)
    clock.now += 1
    bar.advance("a-very-long-skill-name-indeed")
    last = stream.getvalue().split("\r")[-1]
    assert len(last) == 29


def test_a_disabled_instance_writes_nothing(clock):
    bar, stream = make(clock, enabled=False)
    bar.start("x", 2)
    bar.advance("a")
    bar.clear()
    bar.finish()
    assert stream.getvalue() == ""


def test_no_ansi_codes_are_written(clock):
    bar, stream = make(clock)
    bar.start("x", 2)
    clock.now += 1
    bar.advance("a")
    bar.finish()
    assert "\033" not in stream.getvalue()
