import logging
import time
from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np

from guimauve.detection.detector import Box, Detector, Match, Point
from guimauve.detection.feature_matching import FeatureMatching
from guimauve.detection.report import LocateReport, VariantReport, VariantStatus
from guimauve.detection.sort import sort_ranked
from guimauve.detection.template_matching import TemplateMatching
from guimauve.drivers.driver import Screen
from guimauve.enums import MatchSort, OcrFidelity, ScreenArea
from guimauve.log import fields
from guimauve.models.area import Area
from guimauve.models.element import Element
from guimauve.models.variant import ImageVariant, Target, TextVariant, Variant

if TYPE_CHECKING:
    from guimauve.detection.ocr import Ocr


def new_ocr() -> "Ocr":
    """Gives the OCR engine, imported on use: it needs the ocr extra.

    :raises MissingExtraError: If the ocr extra is not installed.
    """
    from guimauve.detection.ocr import Ocr

    return Ocr()


DETECTORS: dict[str, Callable[[], Detector]] = {
    "template": TemplateMatching,
    "feature": FeatureMatching,
    "ocr": new_ocr,
}

logger = logging.getLogger(__name__)

TargetSpec = str | tuple[int, int] | list[int] | None
Stopped = Callable[[], bool] | None
"""Tells whether the caller stopped the search; checked between two steps, None to never stop."""


class SearchStoppedError(Exception):
    """The caller stopped the search before its end."""


def to_area(screen_area: Area | ScreenArea | None, image: np.ndarray, screen: int | None = None) -> Area | None:
    """Converts a screen area to an absolute area sized from the given image, and checks it fits in that image.

    :param screen_area: Area to convert, relative to the image.
    :param image: Image the area applies to.
    :param screen: Number of the screen the image comes from, used in the error message.
    :return: The absolute area, or None when no area is given.
    :raises ValueError: If the area exceeds the image.
    """
    h, w, _ = image.shape
    if isinstance(screen_area, ScreenArea):
        return screen_area.get_area((w, h))
    if screen_area and (screen_area.right > w or screen_area.bottom > h):
        where = f"screen {screen}: {w}x{h}" if screen is not None else f"the screen size {w}x{h}"
        raise ValueError(f"Area {screen_area.as_ltrb()} exceeds {where}")
    return screen_area


def screens_to_search(screen: int | list[int] | None, screens: list[Screen]) -> list[int]:
    """Lists the screens to search, in order.

    :param screen: Screen number or list of screen numbers; None means the primary screen.
    :param screens: Screens listed by the driver; empty when the driver cannot list them (VNC).
    :return: The screen numbers to search; a single one when the driver cannot list screens.
    """
    wanted = screen if isinstance(screen, list) else [1 if screen is None else screen]
    return wanted if screens else wanted[:1]


def screen_origin(screen: int, screens: list[Screen]) -> tuple[int, int]:
    """Gives the desktop position of a screen's top-left corner.

    :param screen: Screen number.
    :param screens: Screens listed by the driver; empty when the driver cannot list them (VNC).
    :return: The (left, top) position, (0, 0) when the driver cannot list screens.
    :raises ValueError: If the screen does not exist.
    """
    if not screens:
        return 0, 0
    if not 0 <= screen < len(screens):
        raise ValueError(f"Screen {screen} does not exist: {len(screens) - 1} screens available")
    return screens[screen].left, screens[screen].top


def position_origin(screen: int, screens: list[Screen]) -> tuple[int, int]:
    """Gives the desktop position from which a fixed position is counted.

    :param screen: Screen number; 0 counts from the primary screen, whose corner is the desktop origin.
    :param screens: Screens listed by the driver; empty when the driver cannot list them (VNC).
    :return: The (left, top) position of the screen, (0, 0) for screen 0.
    """
    return (0, 0) if screen == 0 else screen_origin(screen, screens)


def screen_at(point: Point, screens: list[Screen]) -> int | None:
    """Finds the screen showing a desktop point.

    :param point: Point in desktop coordinates.
    :param screens: Screens listed by the driver; empty when the driver cannot list them (VNC).
    :return: The number of the screen showing the point, None if no screen shows it or the driver cannot list them.
    """
    return next((number for number, screen in enumerate(screens[1:], start=1) if _contains(screen, point)), None)


def crop_screen(desktop: np.ndarray, screens: list[Screen], screen: int) -> np.ndarray:
    """Cuts one screen out of the image of all screens.

    :param desktop: Image of all screens (screen 0).
    :param screens: Screens listed by the driver.
    :param screen: Number of the screen to cut out.
    :return: The image of that screen.
    """
    bounding, rect = screens[0], screens[screen]
    x, y = rect.left - bounding.left, rect.top - bounding.top
    return desktop[y : y + rect.height, x : x + rect.width]


def locate_element(
    element: Element,
    grab: Callable[[int], np.ndarray],
    screens: list[Screen],
    mouse_position: tuple[int, int],
    stopped: Stopped = None,
) -> LocateReport:
    """Locates a resolved element on its screens, in desktop coordinates.

    A fixed position is relative to the first screen searched, or to the primary screen for all screens (0), and
    needs no capture. Otherwise each variant is searched on each screen, variant by variant, stopping at the first
    match unless ``find_all`` is set, in which case all matches are merged.

    The matches are sorted once, here: screen by screen in the order of the screens searched, then by ``match_sort``
    within each screen. The image of all screens (0) counts as a single screen, sorted from the corners of the desktop.
    Without ``find_all`` the matches come from one variant on one screen and are sorted by that variant's
    ``match_sort``; with it, by the element's.

    :param element: Element whose settings are merged with the element and default values.
    :param grab: Captures a screen by its number; each screen is captured at most once.
    :param screens: Screens listed by the driver; empty when the driver cannot list them (VNC).
    :param mouse_position: Current mouse position, for positions relative to the mouse.
    :param stopped: Checked before each variant, screen and detection method; a detection already started ends first.
    :return: The matches in desktop coordinates, with the outcome of each variant.
    :raises SearchStoppedError: If stopped tells so.
    """
    to_search = screens_to_search(element.screen, screens)

    if element.has_coordinates():
        left, top = position_origin(to_search[0], screens)
        x, y = element.resolve_coordinates(*mouse_position)
        x += left if element.x is not None else 0
        y += top if element.y is not None else 0
        # Not logged here: the controller locates again at a fixed position the elements it has already found
        return LocateReport(matches=[Match(box=None, target=Point(x, y), confidence=1.0)], fixed_position=True)

    images: dict[int, np.ndarray] = {}

    def image_of(screen: int) -> np.ndarray:
        if screen not in images:
            images[screen] = grab(screen)
        return images[screen]

    variants = list(element.variants or [])
    reports: list[VariantReport] = []
    found: list[tuple[int, Match]] = []  # (rank of the screen in to_search, match)
    origins: list[tuple[int, int]] = []  # (index of the variant, screen) of each match of found

    for index, variant in enumerate(variants):
        report = _locate_on_screens(variant, image_of, to_search, screens, element.target, element.find_all, stopped)
        reports.append(report)
        for screen, match in zip(report.match_screens, report.matches):
            found.append((to_search.index(screen), match))
            origins.append((index, screen))
        if report.matches and not element.find_all:
            reports.extend(VariantReport(v, VariantStatus.SKIPPED) for v in variants[index + 1 :])
            return _report(found, origins, variant.match_sort, reports)

    return _report(found, origins, element.match_sort, reports)


def locate_text(
    text: str,
    grab: Callable[[int], np.ndarray],
    screens: list[Screen],
    screen: int | list[int] | None,
    screen_area: Area | ScreenArea | None,
    fidelity: OcrFidelity,
    confidence_threshold: float,
) -> list[Match]:
    """Locates a text on each screen to search.

    :param text: Text to find.
    :param grab: Captures a screen by its number.
    :param screens: Screens listed by the driver; empty when the driver cannot list them (VNC).
    :param screen: Screen number or list of screen numbers to search.
    :param screen_area: Area to search, applied to each screen.
    :param fidelity: OCR fidelity.
    :param confidence_threshold: Minimum OCR confidence.
    :return: Every occurrence, in desktop coordinates.
    """
    matches: list[Match] = []
    for number in screens_to_search(screen, screens):
        image = grab(number)
        area = to_area(screen_area, image, number)
        found = new_ocr().locate_text_on_image(
            image, text, fidelity, confidence_threshold, area=area.as_xywh() if area else None
        )
        logger.debug(
            "text %r on screen %s: %d match(es)",
            text,
            number,
            len(found),
            extra=fields(text=text, screen=number, matches=len(found)),
        )
        matches.extend(_to_desktop(found, number, screens))
    return matches


def locate_variant(variant: Variant, image: np.ndarray, target: TargetSpec, stopped: Stopped = None) -> VariantReport:
    """Locates a resolved variant on one image.

    Image variants try their enabled detection methods in ``DETECTORS`` order; the first one that finds something
    wins. Text variants are searched with OCR.

    :param variant: Variant whose settings are merged with the element and default values.
    :param image: Image to search.
    :param target: Target to click: its name, its coordinates in the variant image, or None for the default one.
    :param stopped: Checked before each detection method.
    :return: The outcome of the search, with matches in image coordinates.
    :raises SearchStoppedError: If stopped tells so.
    """
    if isinstance(variant, ImageVariant):
        return _locate_image(variant, image, target, stopped)
    if isinstance(variant, TextVariant):
        return _locate_text(variant, image)
    return VariantReport(variant, VariantStatus.NOT_FOUND)


def _locate_on_screens(
    variant: Variant,
    image_of: Callable[[int], np.ndarray],
    to_search: list[int],
    screens: list[Screen],
    target: TargetSpec,
    find_all: bool | None,
    stopped: Stopped = None,
) -> VariantReport:
    """Searches one variant on each screen, in order, and merges what it finds in desktop coordinates.

    :param variant: Variant to search.
    :param image_of: Gives the image of a screen, captured once.
    :param to_search: Screen numbers to search, in order.
    :param screens: Screens listed by the driver.
    :param target: Target to click.
    :param find_all: Whether to search every screen instead of stopping at the first match.
    :param stopped: Checked before each screen.
    :return: The outcome of the search, with the screens skipped because the image does not fit.
    """
    method: str | None = None
    matches: list[Match] = []
    unfit: list[int] = []
    match_screens: list[int] = []
    for screen in to_search:
        _check(stopped)
        image = image_of(screen)
        if not _fits(variant, image, screen):
            unfit.append(screen)
            logger.debug(
                "variant %s on screen %s: skipped, the image is larger than the search area",
                variant.name,
                screen,
                extra=fields(variant=variant.name, screen=screen, status="unfit"),
            )
            continue
        start = time.perf_counter()
        report = locate_variant(variant, image, target, stopped)
        found = _to_desktop(report.matches, screen, screens)
        if logger.isEnabledFor(logging.DEBUG):
            duration = time.perf_counter() - start
            best = max((match.confidence for match in found), default=None)
            logger.debug(
                "variant %s on screen %s: %s in %.3f s",
                variant.name,
                screen,
                f"{len(found)} match(es) by {report.method}, best confidence {best:.2f}" if found else "not found",
                duration,
                extra=fields(
                    variant=variant.name,
                    screen=screen,
                    status="found" if found else "not found",
                    method=report.method if found else None,
                    matches=len(found),
                    confidence=best,
                    duration=round(duration, 3),
                ),
            )
        if found:
            method = method or report.method
            matches.extend(found)
            match_screens.extend([screen] * len(found))
            if not find_all:
                break
    status = VariantStatus.FOUND if matches else VariantStatus.NOT_FOUND
    return VariantReport(variant, status, method, matches, unfit, match_screens)


def _check(stopped: Stopped) -> None:
    if stopped is not None and stopped():
        raise SearchStoppedError()


def _fits(variant: Variant, image: np.ndarray, screen: int) -> bool:
    """Checks whether the image of an image variant fits in the search area of a screen; text always fits.

    :param variant: Variant to check.
    :param image: Image of the screen.
    :param screen: Number of the screen, used in error messages.
    :return: True if the variant image fits in the search area.
    """
    if not isinstance(variant, ImageVariant):
        return True
    needle, _ = _crop_to_match_area(variant, variant.load().image, None)
    area = to_area(variant.search_area, image, screen)
    height, width = (area.height, area.width) if area else image.shape[:2]
    return needle.shape[0] <= height and needle.shape[1] <= width


def _to_desktop(matches: list[Match], screen: int, screens: list[Screen]) -> list[Match]:
    """Moves matches found on the image of a screen to desktop coordinates.

    On the image of all screens (0), matches in the gaps between screens are dropped.

    :param matches: Matches in image coordinates.
    :param screen: Number of the screen the image comes from.
    :param screens: Screens listed by the driver.
    :return: The matches in desktop coordinates.
    """
    left, top = screen_origin(screen, screens)
    moved = [_shift(match, left, top) for match in matches]
    if screen == 0 and screens:
        moved = [m for m in moved if any(_contains(s, m.target) for s in screens[1:])]
    return moved


def _shift(match: Match, dx: int, dy: int) -> Match:
    box = None if match.box is None else Box(*(Point(p.x + dx, p.y + dy) for p in match.box))
    return Match(box=box, target=Point(match.target.x + dx, match.target.y + dy), confidence=match.confidence)


def _contains(screen: Screen, point: Point) -> bool:
    return screen.left <= point.x < screen.left + screen.width and screen.top <= point.y < screen.top + screen.height


def _locate_image(variant: ImageVariant, image: np.ndarray, target: TargetSpec, stopped: Stopped) -> VariantReport:
    needle = variant.load().image
    resolved = _resolve_target(variant, target)
    needle, resolved = _crop_to_match_area(variant, needle, resolved)
    search_area = to_area(variant.search_area, image)

    for detection, detector in DETECTORS.items():
        if not getattr(variant, f"use_{detection}"):
            continue
        _check(stopped)
        logger.debug("variant %s: trying %s", variant.name, detection, extra=fields(variant=variant.name))
        matches = detector().locate(
            needle,
            image,
            target=None if not resolved else [resolved.x, resolved.y],
            area=search_area.as_xywh() if search_area else None,
            match_sort=None,  # sorted once all screens are searched, see locate_element
            limit=-1,
            params={
                k.removeprefix(f"{detection}_"): v
                for k, v in variant.to_dict().items()
                if k.startswith(f"{detection}_")
            },
        )
        if matches:
            return VariantReport(variant, VariantStatus.FOUND, detection, matches)

    return VariantReport(variant, VariantStatus.NOT_FOUND)


def _locate_text(variant: TextVariant, image: np.ndarray) -> VariantReport:
    fidelity, threshold = variant.text_fidelity, variant.text_confidence_threshold
    if fidelity is None or threshold is None:
        raise ValueError(f"Text variant '{variant.name}' must be resolved before being located")

    search_area = to_area(variant.search_area, image)
    matches = new_ocr().locate_text_on_image(
        image,
        variant.text,
        fidelity,
        threshold,
        area=search_area.as_xywh() if search_area else None,
    )
    status = VariantStatus.FOUND if matches else VariantStatus.NOT_FOUND
    return VariantReport(variant, status, "ocr", matches)


def _resolve_target(variant: ImageVariant, target: TargetSpec) -> Target | None:
    """Returns a copy of the target to click, in image coordinates, or None for the centre of the match."""
    if isinstance(target, (tuple, list)):
        return Target(name="", x=target[0], y=target[1])

    name = target or variant.default_target
    for candidate in variant.targets or []:
        if candidate.name == name:
            return candidate.model_copy()
    return None


def _crop_to_match_area(
    variant: ImageVariant, image: np.ndarray, target: Target | None
) -> tuple[np.ndarray, Target | None]:
    """Keeps only the match area of the image, and moves the target into the cropped image."""
    area = variant.match_area
    if not area:
        return image, target

    image = image[area.top : area.bottom, area.left : area.right]
    if target:
        target.x -= area.left
        target.y -= area.top
    return image, target


def _report(
    found: list[tuple[int, Match]],
    origins: list[tuple[int, int]],
    match_sort: MatchSort | None,
    reports: list[VariantReport],
) -> LocateReport:
    """Sorts the matches found, keeping the variant and the screen of each.

    :param found: Pairs of (rank of the screen, match).
    :param origins: Index of the variant and screen of each match of found, in the same order.
    :param match_sort: Order of the matches within a screen.
    :param reports: Outcome of each variant.
    :return: The report of the element.
    """
    origin = {id(match): source for (_, match), source in zip(found, origins)}  # each match is a distinct object
    matches = _sort(found, match_sort)
    return LocateReport(
        matches=matches,
        variants=reports,
        match_screens=[origin[id(match)][1] for match in matches],
        match_variants=[origin[id(match)][0] for match in matches],
    )


def _sort(found: list[tuple[int, Match]], match_sort: MatchSort | None) -> list[Match]:
    """Sorts matches by the rank of their screen, then by ``match_sort`` within a screen."""
    return [match for _, match in sort_ranked(found, match_sort)]
