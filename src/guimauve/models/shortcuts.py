"""Elements built from a single value, for scripts and one-off actions.

`Model` has its own ``__init__``, so pydantic calls these again on validation with the fields as keywords only: their
main value is optional, and without it the fields are passed on as they are.
"""

from os import PathLike
from pathlib import Path
from typing import Any

from guimauve.models.element import Element
from guimauve.models.variant import ImageVariant, TextVariant


class Position(Element):
    """An element at a fixed position, e.g. ``Position(120, 340)`` or ``Position(match.target, screen=2)``.

    The position is relative to its screen, the default one if none is given (screen 0 for the whole desktop).
    """

    def __init__(self, x: int | tuple[int, int] | None = None, y: int | None = None, **properties: Any):
        if isinstance(x, tuple):  # a point, e.g. ctrl.mouse_position or match.target
            x, y = x
        if x is not None:
            if y is None:
                raise TypeError("Position needs an x and a y, or a point")
            properties.setdefault("name", f"({x}, {y})")
            properties.update(x=x, y=y)
        super().__init__(**properties)


class Offset(Element):
    """An element at an offset from the mouse, e.g. ``Offset(0, 40)``."""

    def __init__(self, dx: int | None = None, dy: int | None = None, **properties: Any):
        if dx is not None or dy is not None:
            if dx is None or dy is None:
                raise TypeError("Offset needs a dx and a dy")
            properties.setdefault("name", f"offset({dx}, {dy})")
            properties.update(rel_x=dx, rel_y=dy)
        super().__init__(**properties)


class Image(Element):
    """An element found by one image, e.g. ``Image("images/ok.png", timeout=5)``."""

    def __init__(self, path: str | PathLike[str] | None = None, **properties: Any):
        if path is not None:
            path = Path(path)
            properties.setdefault("name", path.name)
            properties["variants"] = [ImageVariant(name=path.name, path=path)]
        super().__init__(**properties)


class Text(Element):
    """An element found by one text, e.g. ``Text("Saved", screen=2)``."""

    def __init__(self, text: str | None = None, **properties: Any):
        if text is not None:
            properties.setdefault("name", f"text {text!r}")
            properties["variants"] = [TextVariant(name="text", text=text)]
        super().__init__(**properties)
