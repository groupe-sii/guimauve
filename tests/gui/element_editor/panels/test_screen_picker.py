import numpy as np
import pytest
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox, QWidget

from guimauve.drivers.driver import Screen
from guimauve.enums import ScreenArea
from guimauve.gui.element_editor.canvas.region import Region
from guimauve.gui.element_editor.overlays import Selection, SelectionMode
from guimauve.gui.element_editor.panels import ScreenPicker
from guimauve.gui.element_editor.panels.screen_picker import area_in_capture, offset, screens_offered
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


AREA_ON_SCREEN = Area(left=10, top=20, right=300, bottom=200)


@pytest.mark.parametrize(
    ("area", "screen", "number", "size", "expected"),
    [
        (None, 1, 1, (1920, 1080), None),  # the whole capture
        (ScreenArea.FULL, 1, 1, (1920, 1080), None),
        (AREA_ON_SCREEN, 2, 2, (1280, 800), (10, 20, 300, 200)),
        (ScreenArea.LEFT, 1, 1, (1920, 1080), (0, 0, 960, 1080)),
        (Area(left=100, top=100, right=5000, bottom=5000), 1, 1, (1920, 1080), (100, 100, 1920, 1080)),  # cut
        # With screen 0, relative to the whole desktop, which starts 1280 px left of the primary screen
        (Area(left=1280, top=0, right=1500, bottom=50), 0, 1, (1920, 1080), (0, 0, 220, 50)),
        (Area(left=1280, top=0, right=1500, bottom=50), 0, 2, (1280, 800), (1280, 0, 1280, 0)),  # not on screen 2
        (ScreenArea.LEFT, 0, 2, (1280, 800), (0, 0, 1280, 800)),  # half the desktop covers screen 2
    ],
)
def test_area_in_capture(area, screen, number, size, expected):
    assert area_in_capture(area, screen, number, size, SCREENS) == expected


def test_area_in_a_remote_capture():
    assert area_in_capture(AREA_ON_SCREEN, 0, 1, (1024, 768), ScreenMap([])) == (10, 20, 300, 200)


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


class View(QObject):
    finished = Signal()

    def __init__(self, views, title):
        super().__init__()
        self.views, self.title = views, title
        View.last = self

    def start(self):
        pass

    def close(self):
        self.finished.emit()


@pytest.fixture
def picker(qtbot):
    Session.last = None
    View.last = None
    made = []  # kept for the whole test, as the editor keeps its picker: else collected while it captures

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
        made.append(screen_picker := ScreenPicker(service, window, Session, View))
        return screen_picker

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


def shown(qtbot) -> View:
    """The view of the search area, once the screens are captured."""
    qtbot.waitUntil(lambda: View.last is not None, timeout=1000)
    return View.last


def test_show_the_search_area(picker, qtbot):
    screen_picker = picker()

    screen_picker.show_area(2, Area(left=1, top=2, right=8, bottom=9))
    view = shown(qtbot)

    (screen,) = view.views
    assert screen.number == 2 and screen.searched
    assert screen.area == (1, 2, 8, 9)
    assert int(screen.image[0, 0, 0]) > 2  # captured now, after the two screens captured at opening
    assert view.title == "Search area · x 1, y 2, 7 × 7"
    assert screen_picker.is_busy()
    view.close()
    assert not screen_picker.is_busy()


def test_show_a_part_of_every_screen(picker, qtbot):
    picker().show_area([2, 1], ScreenArea.LEFT)
    view = shown(qtbot)

    assert [screen.number for screen in view.views] == [2, 1]
    assert [screen.area for screen in view.views] == [(0, 0, 5, 10), (0, 0, 5, 10)]  # the left half of each capture
    assert view.title == "Search area · Left half"


def test_show_the_whole_screen(picker, qtbot):
    picker().show_area(None, None)
    view = shown(qtbot)

    assert [(screen.number, screen.area) for screen in view.views] == [(1, None)]
    assert view.title == "Search area · Full screen"


def test_nothing_shown_while_drawing(picker, qtbot):
    screen_picker = picker()

    screen_picker.pick_area(2, lambda area: None)
    screen_picker.show_area(2, None)
    opened(qtbot)
    qtbot.wait(50)

    assert View.last is None


def test_nothing_shown_when_the_capture_fails(picker, qtbot, monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: warnings.append(text))
    screen_picker = picker(fail_later=True)

    screen_picker.show_area(2, None)
    qtbot.waitUntil(lambda: bool(warnings), timeout=1000)

    assert View.last is None
    assert not screen_picker.is_busy()
