import importlib
import logging
from typing import TYPE_CHECKING, Any

from guimauve.utils.screen import set_dpi_awareness

# A library shows no log by itself: the application chooses, see guimauve.setup_logging
logging.getLogger(__name__).addHandler(logging.NullHandler())

set_dpi_awareness()

if TYPE_CHECKING:
    from guimauve.checks import EnvironmentCheckError
    from guimauve.controller import Controller
    from guimauve.enums import Button, Key, MatchSort, Menu, MouseDirection, OcrFidelity, ScreenArea
    from guimauve.log import setup_logging
    from guimauve.models.area import Area
    from guimauve.models.data import Data
    from guimauve.models.element import Element
    from guimauve.models.parameters import VNC, Checks, Parameters, ScreenCheck
    from guimauve.models.replay import Replay
    from guimauve.models.shortcuts import Image, Offset, Position, Text
    from guimauve.models.variant import ImageVariant, TextVariant

__all__ = [
    "Controller",
    "Button",
    "Key",
    "MatchSort",
    "Menu",
    "MouseDirection",
    "OcrFidelity",
    "ScreenArea",
    "Area",
    "Data",
    "Element",
    "Position",
    "Offset",
    "Image",
    "Text",
    "Parameters",
    "VNC",
    "Checks",
    "ScreenCheck",
    "EnvironmentCheckError",
    "Replay",
    "ImageVariant",
    "TextVariant",
    "setup_logging",
]

_MAPPING = {
    "Controller": "guimauve.controller",
    "Button": "guimauve.enums",
    "Key": "guimauve.enums",
    "MatchSort": "guimauve.enums",
    "Menu": "guimauve.enums",
    "MouseDirection": "guimauve.enums",
    "OcrFidelity": "guimauve.enums",
    "ScreenArea": "guimauve.enums",
    "Area": "guimauve.models.area",
    "Data": "guimauve.models.data",
    "Element": "guimauve.models.element",
    "Position": "guimauve.models.shortcuts",
    "Offset": "guimauve.models.shortcuts",
    "Image": "guimauve.models.shortcuts",
    "Text": "guimauve.models.shortcuts",
    "Parameters": "guimauve.models.parameters",
    "VNC": "guimauve.models.parameters",
    "Checks": "guimauve.models.parameters",
    "ScreenCheck": "guimauve.models.parameters",
    "EnvironmentCheckError": "guimauve.checks",
    "Replay": "guimauve.models.replay",
    "ImageVariant": "guimauve.models.variant",
    "TextVariant": "guimauve.models.variant",
    "setup_logging": "guimauve.log",
}


def __getattr__(name: str) -> Any:
    if name in _MAPPING:
        module_path = _MAPPING[name]
        module = importlib.import_module(module_path)
        value = getattr(module, name)

        globals()[name] = value
        return value

    raise AttributeError(f"module {__name__} has no attribute {name}")


def __dir__():
    return sorted(__all__)
