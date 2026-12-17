import subprocess
import sys
import textwrap

import pytest

from guimauve.utils.extras import EXTRAS, MissingExtraError, require_extra

HEAVY_MODULES = [module for modules in EXTRAS.values() for module in modules]


def run_python(code: str) -> subprocess.CompletedProcess:
    """Runs code in a new interpreter, whose imports do not depend on the tests run before."""
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(code)], capture_output=True, text=True, timeout=120, check=False
    )


def test_require_extra_passes_when_installed():
    require_extra("ocr", "OCR")


def test_require_extra_names_the_missing_extra(monkeypatch):
    monkeypatch.setitem(sys.modules, "vncdotool", None)

    with pytest.raises(MissingExtraError) as error:
        require_extra("vnc", "The VNC driver")

    assert error.value.extra == "vnc"
    assert error.value.name == "vncdotool"
    assert str(error.value) == "The VNC driver needs the 'vnc' extra: pip install \"guimauve[vnc]\""


def test_core_modules_do_not_import_the_extras():
    result = run_python(
        f"""
        import sys

        import guimauve.cli
        import guimauve.controller
        import guimauve.detection.locate
        from guimauve import Image, Offset, Position, Text

        print([module for module in {HEAVY_MODULES!r} if module in sys.modules])
        """
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


@pytest.mark.parametrize(
    ("blocked", "code", "extra"),
    [
        ("vncdotool", "from guimauve.controller import DRIVERS; DRIVERS['vnc']()", "vnc"),
        ("paddleocr", "from guimauve.detection.locate import new_ocr; new_ocr()", "ocr"),
        ("PySide6", "import guimauve.gui.element_editor.app", "gui"),
        ("PySide6", "import guimauve.gui.element_editor_legacy", "gui"),
        ("PySide6", "import guimauve.gui.replay_editor", "gui"),
    ],
)
def test_missing_extra_is_reported_on_use(blocked, code, extra):
    result = run_python(
        f"""
        import sys

        sys.modules[{blocked!r}] = None

        from guimauve.utils.extras import MissingExtraError

        try:
            {code}
        except MissingExtraError as error:
            print(error.extra)
        """
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == extra
