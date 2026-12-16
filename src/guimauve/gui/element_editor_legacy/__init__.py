"""Old element editor, kept as a fallback with GUIMAUVE_EDITOR=legacy; no new features."""

import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Optional

from guimauve.utils.extras import require_extra

require_extra("gui", "The element editor")

from PySide6.QtCore import QLocale, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QStyleFactory  # noqa: E402

from guimauve.gui.element_editor_legacy.icons import icons  # noqa: E402
from guimauve.gui.element_editor_legacy.main_window import MainWindow  # noqa: E402
from guimauve.gui.element_editor_legacy.widgets.overlay_manager import OverlayManager  # noqa: E402
from guimauve.models.element import Element  # noqa: E402
from guimauve.models.parameters import DefaultProperties  # noqa: E402

QLocale.setDefault(QLocale.c())


@dataclass
class Context:
    element: Element
    default: DefaultProperties
    capture_provider: Callable
    message: str
    action: str


def start_element_editor(context: Context) -> tuple[Element, bool]:
    """
    Start the Element Editor application.

    Ensures a QApplication instance exists, injects the capture provider,
    and executes the event loop for the editor window.

    :param context: The context with the element, default parameters, the capture provider,
                    a message when GUI is triggered, etc.
    :return: The updated element and if it must be saved
    """
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)

    QApplication.setWindowIcon(icons.WINDOW_ICON)
    QApplication.setStyle(QStyleFactory.create("Fusion"))

    OverlayManager.capture_provider = context.capture_provider
    OverlayManager.initial_capture = context.capture_provider()

    window = MainWindow(context)
    window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    window.setWindowFlags(window.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
    window.show()

    app.exec()
    time.sleep(0.5)

    return window.element_manager.element, window.to_save
