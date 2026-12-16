import numpy as np
import pytest

import guimauve.controller as controller_module
from guimauve.detection.detector import Box, Match, Point
from guimauve.models.element import Element
from guimauve.models.variant import ImageVariant

# The menu item clicked: 60 x 20 px at (100, 10); its highlight, one row high, then the menu it opens under it
OPENER = Match(
    box=Box(Point(100, 10), Point(160, 10), Point(160, 30), Point(100, 30)), target=Point(130, 20), confidence=1
)
HEIGHT, WIDTH = 400, 600


def frame(*rects) -> np.ndarray:
    """A screen with these (left, top, right, bottom) rectangles painted."""
    image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    for left, top, right, bottom in rects:
        image[top:bottom, left:right] = 200
    return image


HIGHLIGHT = (90, 8, 300, 32)
STALE, HOVERED = frame(), frame(HIGHLIGHT)
HALF_OPEN, OPEN = frame(HIGHLIGHT, (90, 32, 300, 100)), frame(HIGHLIGHT, (90, 32, 300, 200))


def is_whole(area) -> bool:
    """The search area of the whole screen, as the detector gets it."""
    return area in (None, (0, 0, WIDTH, HEIGHT))


@pytest.fixture
def screen(fake_driver, monkeypatch):
    """Shows the empty screen until the first click, then a frame of the list at each capture, the last one staying.

    :return: Sets the frames shown after the click.
    """
    frames = [STALE]
    shown = []

    def capture(number, area=None):
        fake_driver.calls.append(("capture", number, area))
        if not any(call[0] == "mouse_down" for call in fake_driver.calls):
            return STALE.copy()
        shown.append(None)
        return frames[min(len(shown), len(frames)) - 1].copy()

    monkeypatch.setattr(fake_driver, "capture", capture)

    def show(*after_click):
        frames[:] = after_click

    return show


@pytest.fixture
def found(detectors):
    """The template detector finds the item, on the whole screen only when whole is set.

    :return: The search areas it was asked to search, in order.
    """
    areas = []

    def make(whole=False):
        def locate(needle, haystack, **kwargs):
            areas.append(kwargs.get("area"))
            return [OPENER] if not whole or is_whole(kwargs.get("area")) else []

        detectors["template"].locate = locate
        return areas

    return make


def item(path, name) -> Element:
    return Element(name=name, timeout=0.05, variants=[ImageVariant(name="v", path=path)])


def test_waits_for_the_menu_to_open_and_settle(controller, screen, found, needle_path):
    screen(STALE, HOVERED, HALF_OPEN, OPEN, OPEN)  # the KVM shows the click late, then the menu as it unrolls
    areas = found()

    controller.browse_menu(item(needle_path, "menu"), item(needle_path, "entry"))

    left, top, width, height = areas[-1]
    # The whole menu, its highlight included, give or take the dilation; not the highlight alone nor half the menu
    assert (left, top) <= (90, 8)
    assert 300 <= left + width <= 320
    assert 200 <= top + height <= 220


def test_searches_the_whole_screen_when_the_menu_misses_the_item(controller, screen, found, needle_path, inputs):
    screen(OPEN)
    areas = found(whole=True)  # the item is outside the region that changed

    controller.browse_menu(item(needle_path, "menu"), item(needle_path, "entry"))

    assert any(not is_whole(area) for area in areas)  # searched in the menu first
    assert is_whole(areas[-1])
    assert [call[0] for call in inputs()].count("mouse_down") == 2  # the item is clicked


def test_searches_the_whole_screen_when_no_menu_shows(controller, screen, found, needle_path, monkeypatch):
    monkeypatch.setattr(controller_module, "MENU_TIMEOUT", 0.05)
    screen(STALE)
    areas = found()

    controller.browse_menu(item(needle_path, "menu"), item(needle_path, "entry"))

    assert is_whole(areas[-1])


def test_the_highlight_alone_is_not_the_menu(controller, screen, found, needle_path, monkeypatch):
    monkeypatch.setattr(controller_module, "MENU_TIMEOUT", 0.05)
    screen(HOVERED)
    areas = found()

    controller.browse_menu(item(needle_path, "menu"), item(needle_path, "entry"))

    assert is_whole(areas[-1])


def test_waits_for_the_menus_rather_than_the_global_sleep(
    make_controller, screen, found, needle_path, sleeps, monkeypatch
):
    monkeypatch.setattr(controller_module, "MENU_TIMEOUT", 0)
    screen(OPEN)
    found()

    make_controller(parameters={"sleep": 0.2}).browse_menu(
        *(item(needle_path, name) for name in ("file", "open", "doc"))
    )

    # Before the first and the last clicks, after the last click, and after the whole: none after the menus open
    assert sleeps.count(0.2) == 4
