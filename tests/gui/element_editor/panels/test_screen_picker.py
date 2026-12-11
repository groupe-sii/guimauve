import numpy as np
import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox, QWidget

from guimauve.drivers.driver import Screen
from guimauve.gui.element_editor.canvas.region import Region
from guimauve.gui.element_editor.overlays import Selection, SelectionMode
from guimauve.gui.element_editor.panels import ScreenPicker
from guimauve.gui.element_editor.panels.screen_picker import offset, screens_offered
from guimauve.gui.element_editor.services import CaptureService
from guimauve.gui.element_editor.system import ScreenMap
from guimauve.models.area import Area

# A screen on the left of the primary one, as mss lists them
DESKTOP = Screen(-1280, 0, 3200, 1080)
PRIMARY = Screen(0, 0, 1920, 1080)
LEFT = Screen(-1280, 100, 1280, 800)
SCREENS = ScreenMap([DESKTOP, PRIMARY, LEFT], qt_screens=[])

POINT, AREA = SelectionMode.POINT, SelectionMode.AREA


@pytest.mark.parametrize(
    ("screen", "mode", "expected"),
    [
        (None, POINT, [1]),
        (2, AREA, [2]),
        (0, POINT, [1, 2]),
        ([2, 1], POINT, [2]),  # a point applies to the first screen of the list
        ([2, 1], AREA, [2, 1]),  # an area to each
        (5, POINT, [1]),  # not captured: the first screen
    ],
)
def test_screens_offered(screen, mode, expected):
    assert screens_offered(screen, mode, [1, 2]) == expected


def test_no_offset_on_a_screen():
    assert offset(Selection(2, point=(10, 20)), 2, SCREENS) == (0, 0)


def test_point_from_the_primary_screen_with_screen_0():
    assert offset(Selection(2, point=(10, 20)), 0, SCREENS) == (-1280, 100)


def test_area_from_the_whole_desktop_with_screen_0():
    assert offset(Selection(1, area=Region(0, 0, 5, 5)), 0, SCREENS) == (1280, 0)


def test_no_offset_on_a_remote_screen():
    assert offset(Selection(1, point=(10, 20)), 0, ScreenMap([])) == (0, 0)


class Session(QObject):
    finished = Signal()

    def __init__(self, captures, mode):
        super().__init__()
        self.captures, self.mode, self.result = captures, mode, None
        Session.last = self

    def start(self):
        pass

    def end(self, result):
        self.result = result
        self.finished.emit()


@pytest.fixture
def picker(qtbot):
    Session.last = None

    def make(screens=SCREENS, fail=False, fail_later=False):
        captures = iter(range(1, 100))

        def provider(number):
            if fail:
                raise RuntimeError("No display")
            capture = next(captures)
            if fail_later and capture > len(screens.numbers()):
                raise RuntimeError("Driver lost")
            return np.full((10, 10, 3), capture, np.uint8)  # each capture of a screen tells its rank

        window = QWidget()
        qtbot.addWidget(window)
        service = CaptureService(provider, screens)
        service.take_initial()
        return ScreenPicker(service, window, Session)

    return make


def opened(qtbot) -> Session:
    """The selection, once the screens are captured."""
    qtbot.waitUntil(lambda: Session.last is not None, timeout=1000)
    return Session.last


def test_pick_a_point(picker, qtbot):
    points = []

    picker().pick_point(0, lambda x, y: points.append((x, y)))
    session = opened(qtbot)
    assert set(session.captures) == {1, 2}
    assert session.mode is POINT
    session.end(Selection(2, point=(10, 20)))

    assert points == [(-1270, 120)]


def test_draw_an_area(picker, qtbot):
    areas = []

    picker().pick_area(2, areas.append)
    session = opened(qtbot)
    assert set(session.captures) == {2}
    session.end(Selection(2, area=Region(1, 2, 30, 40)))

    assert areas == [Area(left=1, top=2, right=30, bottom=40)]


def test_cancelled_gives_nothing(picker, qtbot):
    points = []

    picker().pick_point(None, lambda x, y: points.append((x, y)))
    opened(qtbot).end(None)

    assert points == []


def test_selection_on_screens_captured_now(picker, qtbot):
    picker().pick_area(2, lambda area: None)

    # The two screens were captured at opening, as captures 1 and 2: these are the next ones
    assert int(opened(qtbot).captures[2][0, 0, 0]) > 2


def test_each_selection_captures_again(picker, qtbot):
    screen_picker = picker()

    screen_picker.pick_area(2, lambda area: None)
    first = opened(qtbot)
    first.end(None)
    Session.last = None
    screen_picker.pick_area(2, lambda area: None)

    assert int(opened(qtbot).captures[2][0, 0, 0]) > int(first.captures[2][0, 0, 0])


def test_one_selection_at_a_time(picker, qtbot):
    screen_picker = picker()

    screen_picker.pick_area(2, lambda area: None)
    screen_picker.pick_point(1, lambda x, y: None)
    session = opened(qtbot)
    qtbot.wait(50)

    assert Session.last is session
    assert session.mode is AREA
    assert screen_picker.is_busy()
    session.end(None)
    assert not screen_picker.is_busy()


def test_failed_capture_is_reported(picker, qtbot, monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: warnings.append(text))
    screen_picker = picker(fail_later=True)

    screen_picker.pick_area(2, lambda area: None)
    qtbot.waitUntil(lambda: bool(warnings), timeout=1000)

    assert warnings == ["Capture failed: Driver lost"]
    assert Session.last is None
    assert not screen_picker.is_busy()


def test_unavailable_without_initial_captures(picker):
    assert picker().unavailable is None
    assert picker(fail=True).unavailable == "No display"


def test_nothing_captured_when_unavailable(picker, qtbot):
    screen_picker = picker(fail=True)

    screen_picker.pick_area(2, lambda area: None)
    qtbot.wait(50)

    assert Session.last is None
    assert not screen_picker.is_busy()
