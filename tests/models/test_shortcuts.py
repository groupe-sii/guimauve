from pathlib import Path

import pytest

import guimauve
from guimauve.detection.detector import Point
from guimauve.models.element import Element
from guimauve.models.parameters import Parameters
from guimauve.models.shortcuts import Image, Offset, Position, Text
from guimauve.models.variant import ImageVariant, TextVariant


@pytest.fixture
def image_file(tmp_path):
    path = tmp_path / "ok.png"
    path.write_bytes(b"")
    return path


@pytest.fixture
def shortcuts(image_file):
    return [Position(120, 340), Offset(0, 40), Image(image_file), Text("Saved")]


# --- building ---


def test_shortcuts_are_exported():
    assert (guimauve.Position, guimauve.Offset, guimauve.Image, guimauve.Text) == (Position, Offset, Image, Text)


def test_shortcuts_are_elements(shortcuts):
    assert all(isinstance(shortcut, Element) for shortcut in shortcuts)


def test_position_is_absolute():
    position = Position(120, 340)

    assert (position.x, position.y, position.rel_x, position.rel_y) == (120, 340, None, None)
    assert position.name == "(120, 340)"


@pytest.mark.parametrize("point", [(120, 340), Point(120, 340)])
def test_position_takes_a_point(point):
    position = Position(point, screen=2)

    assert (position.x, position.y, position.screen) == (120, 340, 2)
    assert position.name == "(120, 340)"


def test_position_needs_both_coordinates():
    with pytest.raises(TypeError, match="x and a y"):
        Position(120)


def test_offset_is_relative():
    offset = Offset(0, -40)

    assert (offset.x, offset.y, offset.rel_x, offset.rel_y) == (None, None, 0, -40)
    assert offset.name == "offset(0, -40)"


def test_offset_needs_both_coordinates():
    with pytest.raises(TypeError, match="dx and a dy"):
        Offset(dx=10)


@pytest.mark.parametrize("as_str", [False, True])
def test_image_has_one_image_variant(image_file, as_str):
    image = Image(str(image_file) if as_str else image_file)

    assert image.name == "ok.png"
    assert len(image.variants) == 1
    variant = image.variants[0]
    assert isinstance(variant, ImageVariant)
    assert (variant.name, variant.path) == ("ok.png", Path(image_file))


def test_text_has_one_text_variant():
    text = Text("Saved")

    assert text.name == "text 'Saved'"
    assert len(text.variants) == 1
    variant = text.variants[0]
    assert isinstance(variant, TextVariant)
    assert (variant.name, variant.text) == ("text", "Saved")


def test_properties_are_kept(image_file):
    image = Image(image_file, timeout=5, screen=2, mouse_speed=500, match_index=1)

    assert (image.timeout, image.screen, image.mouse_speed, image.match_index) == (5, 2, 500, 1)


def test_name_can_be_given():
    assert Text("OK", name="ok button").name == "ok button"


def test_shortcuts_have_no_alias(shortcuts):
    assert all(shortcut.alias is None for shortcut in shortcuts)


# --- validation ---


def test_shortcuts_are_valid(shortcuts):
    assert all(shortcut.resolve() == [] for shortcut in shortcuts)


def test_missing_image_is_reported(tmp_path):
    errors = Image(tmp_path / "missing.png").resolve()

    assert [error["type"] for error in errors] == ["file_not_found"]


def test_empty_text_is_reported():
    errors = Text("  ").resolve()

    assert [error["type"] for error in errors] == ["empty"]


def test_negative_position_needs_screen_0():
    assert [error["type"] for error in Position(-10, 5).resolve()] == ["position_negative"]
    assert Position(-10, 5, screen=0).resolve() == []


def test_invalid_property_is_reported():
    errors = Text("OK", timeout=-1).resolve()

    assert [error["loc"] for error in errors] == [("timeout",)]


# --- copies: validation, overrides, update ---


def test_resolve_keeps_the_class_and_values(shortcuts):
    for shortcut in shortcuts:
        before = shortcut.to_dict()
        assert shortcut.resolve() == []
        assert type(shortcut) in (Position, Offset, Image, Text)
        assert shortcut.to_dict() == before


def test_override_keeps_the_class_and_values(shortcuts):
    for shortcut in shortcuts:
        overridden = shortcut(screen=2)

        assert type(overridden) is type(shortcut)
        assert overridden.name == shortcut.name
        assert overridden.screen == 2
        assert overridden.variants == shortcut.variants
        assert overridden.overridden_fields == {"screen"}


def test_without_overrides_restores_the_shortcut():
    clean = Text("OK", screen=1)(screen=2).without_overrides()

    assert type(clean) is Text
    assert (clean.name, clean.screen) == ("text 'OK'", 1)


def test_default_parameters_fill_only_missing_properties():
    default = Parameters().default
    updated = Text("OK", timeout=1).update(default, overwrite=False)

    assert type(updated) is Text
    assert updated.timeout == 1
    assert updated.text_fidelity == default.text_fidelity
