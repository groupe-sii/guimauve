"""Checks guimauve installed without extras: the core imports, each extra is reported missing on use."""

import guimauve.cli  # noqa: F401
from guimauve.controller import DRIVERS
from guimauve.detection.locate import new_ocr
from guimauve.utils.extras import EXTRAS, MissingExtraError


def open_editor():
    import guimauve.gui.element_editor.app  # noqa: F401


USES = {"vnc": DRIVERS["vnc"], "ocr": new_ocr, "gui": open_editor}

assert USES.keys() == EXTRAS.keys(), f"extras without a check: {EXTRAS.keys() - USES.keys()}"

for extra, use in USES.items():
    try:
        use()
    except MissingExtraError as error:
        assert error.extra == extra, f"{extra}: reported {error.extra!r} instead"
        print(f"{extra}: {error}")
    else:
        raise AssertionError(f"the {extra!r} extra is installed in a core install")

print("Core install OK")
