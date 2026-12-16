import numpy as np

from guimauve.utils.image import diff_area


def screen(*rects) -> np.ndarray:
    """A screen with these (left, top, right, bottom) rectangles painted."""
    image = np.zeros((300, 400, 3), dtype=np.uint8)
    for left, top, right, bottom in rects:
        image[top:bottom, left:right] = 200
    return image


def test_no_change():
    assert diff_area(screen(), screen()) is None


def test_largest_region_changed():
    left, top, width, height = diff_area(screen(), screen((10, 10, 30, 20), (100, 100, 200, 250)), dilation_px=0)
    assert (left, top, width, height) == (100, 100, 100, 150)


def test_regions_not_taller_than_a_height_are_left_out():
    row, menu = (100, 10, 300, 34), (50, 100, 110, 160)  # a wide row, larger than the menu, but one row high

    assert diff_area(screen(), screen(row, menu), dilation_px=0) == (100, 10, 200, 24)
    assert diff_area(screen(), screen(row, menu), dilation_px=0, taller_than=40) == (50, 100, 60, 60)
    assert diff_area(screen(), screen(row), dilation_px=0, taller_than=40) is None
