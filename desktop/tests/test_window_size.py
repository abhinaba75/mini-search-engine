from __future__ import annotations

from desktop.app import (
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    WINDOW_FRAME_MARGIN,
    fit_window_size,
)


def test_a_saved_size_that_fits_is_unchanged() -> None:
    assert fit_window_size(1200, 800, (1920, 1055)) == (1200, 800)


def test_without_screen_bounds_the_saved_size_is_kept() -> None:
    # Linux and Windows manage their own window placement.
    assert fit_window_size(1440, 900, None) == (1440, 900)


def test_a_window_larger_than_the_display_is_shrunk_to_fit() -> None:
    visible_width, visible_height = 1440, 875
    width, height = fit_window_size(1600, 1200, (visible_width, visible_height))
    assert width == visible_width
    assert height == visible_height - WINDOW_FRAME_MARGIN
    assert height < visible_height


def test_the_usable_minimum_is_enforced() -> None:
    assert fit_window_size(640, 480) == (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
    assert fit_window_size(0, -10, (0, 0)) == (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)


def test_a_display_smaller_than_the_minimum_still_fits() -> None:
    width, height = fit_window_size(1200, 800, (800, 600))
    assert (width, height) == (800, 600 - WINDOW_FRAME_MARGIN)


def test_invalid_values_do_not_break_the_window() -> None:
    assert fit_window_size("wide", None) == (MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
    assert fit_window_size(1200, 800, (-1, -1)) == (1200, 800)
