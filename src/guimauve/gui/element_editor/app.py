"""Running the editor: the Qt application, the theme and the window, until the window closes."""

import sys

from guimauve.utils.extras import require_extra

require_extra("gui", "The element editor")

from PySide6.QtCore import QEventLoop, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from guimauve.gui.element_editor.contract import Context, EditorResult  # noqa: E402
from guimauve.gui.element_editor.services import CaptureService  # noqa: E402
from guimauve.gui.element_editor.state import Document, Store  # noqa: E402
from guimauve.gui.element_editor.system import ScreenMap, keep_on_top, wait_until_hidden  # noqa: E402
from guimauve.gui.element_editor.theme import ThemeManager, logo  # noqa: E402
from guimauve.gui.element_editor.window import EditorWindow  # noqa: E402

SETTINGS = ("guimauve", "element_editor")

_theme: tuple[QApplication, ThemeManager] | None = None
"""Theme of the running application, kept from one opening of the editor to the next."""


def run(context: Context) -> EditorResult:
    """Opens the editor on the context and returns once its window is closed."""
    app = _application()
    settings = QSettings(*SETTINGS)
    store = Store(Document(context.element, context.code_overrides), context.default, context.screens)
    capture = CaptureService(context.capture_provider, ScreenMap(context.screens))
    capture.take_initial()  # before the window shows, so it is in none of them
    window = EditorWindow(store, _theme_of(app, settings), settings, context, capture)
    capture.set_windows([window])

    loop = QEventLoop()  # also works when an application is already running its own loop
    window.finished.connect(loop.quit)
    keep_on_top(window)
    window.show()  # in the screenshots of the user; out_of_capture only around the captures of the editor
    window.raise_()
    window.activateWindow()
    loop.exec()
    capture.shutdown()  # a capture still running ends before its thread goes
    wait_until_hidden()  # else the run, resuming now, may capture the window still on screen and match it

    assert window.result is not None  # set before finished
    window.deleteLater()
    return window.result


def _application() -> QApplication:
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication(sys.argv[:1] or ["guimauve"])
    app.setWindowIcon(logo())
    return app


def _theme_of(app: QApplication, settings: QSettings) -> ThemeManager:
    global _theme
    if _theme is None or _theme[0] is not app:
        theme = ThemeManager(app, settings)
        theme.apply()
        _theme = (app, theme)
    return _theme[1]
