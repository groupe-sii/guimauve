"""Picking a point or drawing an area on the screens as they are now, for the fixed position and the search area, and
showing the search area on them."""

from collections.abc import Callable, Sequence
from typing import Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMessageBox, QWidget

from guimauve.enums import ScreenArea
from guimauve.gui.element_editor.components import describe
from guimauve.gui.element_editor.overlays import Selection, SelectionMode, SelectionSession
from guimauve.gui.element_editor.overlays.test_session import TestViewSession
from guimauve.gui.element_editor.overlays.test_view import ScreenView
from guimauve.gui.element_editor.panels.capture_flow import FAILED, NO_INITIAL
from guimauve.gui.element_editor.services import Captures, CaptureService
from guimauve.gui.element_editor.system import ScreenMap
from guimauve.models.area import Area

SessionFactory = Callable[[Captures, SelectionMode], SelectionSession]
ViewFactory = Callable[[list[ScreenView], str], TestViewSession]
TITLES = {SelectionMode.POINT: "Pick the click point", SelectionMode.AREA: "Draw the search area"}
SHOWN = "Search area · {area}"


def screens_offered(screen: Any, mode: SelectionMode, numbers: Sequence[int]) -> list[int]:
    """Screens where a value of the element applies, among those captured: those to show for the selection.

    No screen is the primary one, 0 all of them; a list gives its first screen to a point, which is clicked on one
    screen, and all its screens to an area, which applies to each.
    """
    if screen == 0:
        wanted = list(numbers)
    elif isinstance(screen, list):
        wanted = screen[:1] if mode is SelectionMode.POINT else screen
    else:
        wanted = [1 if screen is None else screen]
    return [number for number in wanted if number in numbers] or list(numbers[:1])


def offset(selection: Selection, screen: Any, screens: ScreenMap) -> tuple[int, int]:
    """What to add to a selection, relative to its screen, to make it relative to what the value applies to.

    With screen 0, a point is relative to the primary screen, so it can be negative, and an area to the image of the
    whole desktop, which starts at the top left of all the screens. Otherwise, or without the screens of the driver,
    nothing.
    """
    picked, desktop, primary = screens.driver_screen(selection.screen), screens.desktop(), screens.driver_screen(1)
    if screen != 0 or picked is None or desktop is None or primary is None:
        return 0, 0
    origin = primary if selection.point is not None else desktop
    return picked.left - origin.left, picked.top - origin.top


def area_in_capture(
    area: Area | ScreenArea | None, screen: Any, number: int, size: tuple[int, int], screens: ScreenMap
) -> tuple[int, int, int, int] | None:
    """A search area in the capture of one screen, as (left, top, right, bottom) cut to the capture; None for the whole
    capture.

    With screen 0, the area is relative to the image of the whole desktop, as it is drawn: it is moved to the screen.

    :param size: Size (width, height) of the capture.
    """
    if area is None or area is ScreenArea.FULL:
        return None
    picked, desktop = screens.driver_screen(number), screens.desktop()
    dx = dy = 0
    base = size
    if screen == 0 and picked is not None and desktop is not None:
        dx, dy = picked.left - desktop.left, picked.top - desktop.top
        base = (desktop.width, desktop.height)
    rect = area.get_area(base) if isinstance(area, ScreenArea) else area
    left, top = min(max(rect.left - dx, 0), size[0]), min(max(rect.top - dy, 0), size[1])
    right, bottom = min(max(rect.right - dx, left), size[0]), min(max(rect.bottom - dy, top), size[1])
    return left, top, right, bottom


class ScreenPicker(QObject):
    """Captures the screens, then opens the selection on them and gives what was picked in the coordinates of the
    value: a point (x, y) for the fixed position, an Area for the search area; nothing when cancelled. Can also show
    the search area on them, outside shaded.

    The screens are captured when asked, not at opening: what they show may have changed since. A capture that fails
    is reported in a message, and nothing is picked or shown.

    :param window: Window of the editor, parent of the message and given back the focus afterwards.
    :param session: Builds the selection; the one of all the screens by default.
    :param view: Builds the view of the search area; the full screen of the Test by default.
    """

    def __init__(
        self,
        service: CaptureService,
        window: QWidget,
        session: SessionFactory | None = None,
        view: ViewFactory | None = None,
    ):
        super().__init__(window)
        self._service, self._window = service, window
        self._make_session = session or (
            lambda captures, mode: SelectionSession(captures, service.screens, mode, TITLES[mode])
        )
        self._make_view = view or (lambda views, title: TestViewSession(views, service.screens, title))
        self._session: SelectionSession | TestViewSession | None = None
        self._waiting: Callable[[Captures], None] | None = None  # opens the selection once its capture is taken
        service.captured.connect(self._captured)
        service.failed.connect(self._failed)

    @property
    def unavailable(self) -> str | None:
        """Why nothing can be picked, the driver unable to capture the screens at opening; None when it can."""
        return None if self._service.initial() else (self._service.error or NO_INITIAL)

    def is_busy(self) -> bool:
        """The screens are being captured, or a selection or the view of the search area is open."""
        return self._waiting is not None or self._session is not None

    def pick_point(self, screen: Any, done: Callable[[int, int], None]) -> None:
        """Lets the user click a point on the screens of the value of screen; done gets its coordinates."""

        def picked(selection: Selection) -> None:
            if selection.point is not None:
                dx, dy = offset(selection, screen, self._service.screens)
                done(selection.point[0] + dx, selection.point[1] + dy)

        self._open(SelectionMode.POINT, screen, picked)

    def pick_area(self, screen: Any, done: Callable[[Area], None]) -> None:
        """Lets the user draw an area on the screens of the value of screen; done gets it."""

        def picked(selection: Selection) -> None:
            if selection.area is not None:
                dx, dy = offset(selection, screen, self._service.screens)
                area = selection.area
                done(Area(left=area.left + dx, top=area.top + dy, right=area.right + dx, bottom=area.bottom + dy))

        self._open(SelectionMode.AREA, screen, picked)

    def show_area(self, screen: Any, area: Area | ScreenArea | None) -> None:
        """Shows the search area on the screens of the value of screen, outside shaded, until Esc or a click."""
        self._capture_then(lambda captures: self._show(captures, screen, area))

    def _open(self, mode: SelectionMode, screen: Any, picked: Callable[[Selection], None]) -> None:
        self._capture_then(lambda captures: self._select(captures, mode, screen, picked))

    def _capture_then(self, then: Callable[[Captures], None]) -> None:
        # A capture already running was asked by another flow, which opens its own selection on it
        if self.is_busy() or self.unavailable is not None or self._service.is_capturing():
            return
        self._waiting = then
        self._service.capture_now()

    def _captured(self) -> None:
        if (select := self._waiting) is not None:
            self._waiting = None
            select(self._service.last())

    def _failed(self) -> None:
        if self._waiting is not None:
            self._waiting = None
            QMessageBox.warning(self._window, "Capture the screens", FAILED.format(error=self._service.error))

    def _select(
        self, captures: Captures, mode: SelectionMode, screen: Any, picked: Callable[[Selection], None]
    ) -> None:
        shown = screens_offered(screen, mode, sorted(captures))
        session = self._make_session({number: captures[number] for number in shown}, mode)
        self._session = session

        def finished() -> None:
            self._session = None
            if session.result is not None:
                picked(session.result)
            self._give_back()

        session.finished.connect(finished)
        session.start()

    def _show(self, captures: Captures, screen: Any, area: Area | ScreenArea | None) -> None:
        views = []
        for number in screens_offered(screen, SelectionMode.AREA, sorted(captures)):
            image = captures[number]
            size = (image.shape[1], image.shape[0])
            shown = area_in_capture(area, screen, number, size, self._service.screens)
            views.append(ScreenView(number, image, True, shown, None, ()))
        title = SHOWN.format(area=describe(ScreenArea.FULL if area is None else area))
        session = self._make_view(views, title)
        self._session = session

        def finished() -> None:
            self._session = None
            session.deleteLater()
            self._give_back()

        session.finished.connect(finished)
        session.start()

    def _give_back(self) -> None:
        self._window.raise_()
        self._window.activateWindow()
