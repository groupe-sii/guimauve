import logging
from pathlib import Path

import pytest

from guimauve.detection.detector import Match, Point
from guimauve.enums import OcrFidelity
from guimauve.models.shortcuts import Image, Offset, Position, Text


def match(x, y, confidence=1.0) -> Match:
    return Match(box=None, target=Point(x, y), confidence=confidence)


def moves(inputs) -> list[tuple]:
    return [call for call in inputs() if call[0] == "mouse_move"]


# --- one action per kind ---


def test_click_on_position(controller, inputs):
    controller.click(on=Position(120, 340))

    assert moves(inputs)[-1] == ("mouse_move", 120, 340)


def test_click_on_a_point(controller, inputs):
    controller.click(on=Position(Point(120, 340)))

    assert moves(inputs)[-1] == ("mouse_move", 120, 340)


def test_move_by_offset(controller, fake_driver, inputs):
    fake_driver.position = (500, 400)

    controller.move(on=Offset(0, 40))

    assert moves(inputs)[-1] == ("mouse_move", 500, 440)


def test_click_on_image(controller, detectors, needle_path, inputs):
    detectors["template"].matches = [match(812, 233)]

    controller.click(on=Image(needle_path))

    assert moves(inputs)[-1] == ("mouse_move", 812, 233)
    [call] = detectors["template"].calls
    assert call["params"]["grayscale"] is True  # default parameters applied


def test_wait_on_text(controller, ocr):
    ocr.matches = [match(10, 20)]

    result = controller.wait(on=Text("Saved"))

    assert result
    assert result.get("text 'Saved'").match == match(10, 20)
    [(text, fidelity, _, _)] = ocr.calls
    assert (text, fidelity) == ("Saved", OcrFidelity.FAST)  # the default parameter


def test_own_properties_override_the_default_parameters(controller, ocr):
    ocr.matches = [match(10, 20)]

    controller.wait(on=Text("Saved", text_fidelity=OcrFidelity.ACCURATE))

    [(_, fidelity, _, _)] = ocr.calls
    assert fidelity == OcrFidelity.ACCURATE


def test_overridden_shortcut_is_used(controller, ocr):
    ocr.matches = [match(10, 20)]

    assert controller.wait(on=Text("Saved")(text_fidelity=OcrFidelity.ACCURATE))
    [(_, fidelity, _, _)] = ocr.calls
    assert fidelity == OcrFidelity.ACCURATE


def test_wait_on_a_list_of_shortcuts(controller, detectors, ocr, needle_path):
    detectors["template"].matches = [match(1, 2)]
    ocr.matches = [match(10, 20)]

    result = controller.wait(on=[Image(needle_path), Text("Saved")], off=[Image(needle_path, name="gone", timeout=0)])

    assert set(result.results) == {"needle.png", "text 'Saved'", "gone"}
    assert result.get("needle.png").success
    assert result.get("text 'Saved'").success
    assert not result.get("gone").success


def test_locate_position(controller):
    assert controller.locate(element=Position(10, 20)) == [match(10, 20)]


def test_actions_are_logged_with_the_generated_name(controller, ocr, caplog):
    caplog.set_level(logging.INFO, logger="guimauve")
    ocr.matches = [match(10, 20)]

    controller.click(on=Text("Saved"))

    assert any(message.startswith("click on text 'Saved' at (10, 20)") for message in caplog.messages)


# --- failures ---


def test_shortcut_not_found_never_opens_the_editor(make_controller, monkeypatch, ocr):
    controller = make_controller(parameters={"debug_elements": True})
    monkeypatch.setattr(controller, "_trigger_editor", pytest.fail)

    with pytest.raises(Exception, match="Element text 'Saved' not found on screen"):
        controller.click(on=Text("Saved", timeout=0.05))


def test_invalid_shortcut_never_opens_the_editor(make_controller, monkeypatch, tmp_path):
    controller = make_controller(parameters={"debug_elements": True})
    monkeypatch.setattr(controller, "_trigger_editor", pytest.fail)

    with pytest.raises(ValueError, match="File does not exist"):
        controller.click(on=Image(tmp_path / "missing.png"))


@pytest.mark.parametrize("value", ["ok.png", (120, 340), Path("ok.png")])
def test_value_that_is_not_an_element_is_refused(controller, inputs, value):
    with pytest.raises(TypeError, match=r"on expects an Element.*Image\(\.\.\.\), Text\(\.\.\.\)"):
        controller.click(on=value)
    assert inputs() == []


def test_value_in_a_list_is_refused(controller):
    with pytest.raises(TypeError, match="off expects an Element, got str 'Saved'"):
        controller.wait(off=[Text("Saved"), "Saved"])


def test_browse_menu_refuses_a_value_that_is_not_an_element(controller, inputs):
    with pytest.raises(TypeError, match="browse_menu expects an Element"):
        controller.browse_menu(Text("File"), "Save")
    assert inputs() == []
