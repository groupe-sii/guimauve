"""Optional parts of guimauve, installed as extras: ``pip install "guimauve[ocr]"``."""

from importlib.util import find_spec

EXTRAS: dict[str, tuple[str, ...]] = {
    "vnc": ("vncdotool", "twisted"),
    "ocr": ("paddleocr", "paddle"),
    "gui": ("PySide6",),
}
"""Modules each extra brings, checked before using it."""


class MissingExtraError(ImportError):
    """A feature needs an extra that is not installed."""

    def __init__(self, extra: str, feature: str, module: str):
        self.extra = extra
        super().__init__(f'{feature} needs the {extra!r} extra: pip install "guimauve[{extra}]"', name=module)


def require_extra(extra: str, feature: str) -> None:
    """Checks that the modules of an extra are installed, before importing them.

    :param extra: Name of the extra, a key of EXTRAS.
    :param feature: What needs it, starting the error message, e.g. "The VNC driver".
    :raises MissingExtraError: If a module of the extra is missing.
    """
    for module in EXTRAS[extra]:
        if not _installed(module):
            raise MissingExtraError(extra, feature, module)


def _installed(module: str) -> bool:
    try:
        return find_spec(module) is not None
    except ValueError:  # in sys.modules with no spec, as when set to None to block it
        return False
