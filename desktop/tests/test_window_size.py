from __future__ import annotations

from types import SimpleNamespace

from desktop.app import (
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    fit_window_size,
)


def test_a_saved_size_that_fits_is_unchanged() -> None:
    screens = [SimpleNamespace(width=1920, height=1080)]
    assert fit_window_size(1200, 800, screens) == (1200, 800)


def test_a_window_larger_than_the_display_is_shrunk_to_fit() -> None:
    screens = [SimpleNamespace(width=1280, height=800)]
    width, height = fit_window_size(1440, 900, screens)
    assert width == 1177
    assert height == 720
    assert width < 1280 and height < 800


def test_the_usable_minimum_is_enforced() -> None:
    assert fit_window_size(640, 480) == (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
    assert fit_window_size(0, -10, []) == (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)


def test_a_tiny_display_wins_over_the_minimum() -> None:
    screens = [SimpleNamespace(width=800, height=600)]
    assert fit_window_size(1200, 800, screens) == (736, 540)


def test_invalid_values_and_odd_screens_do_not_break_the_window() -> None:
    assert fit_window_size("wide", None) == (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
    assert fit_window_size(1200, 800, [SimpleNamespace(width="?", height=None)]) == (
        1200,
        800,
    )
    assert fit_window_size(1200, 800, [object()]) == (1200, 800)
