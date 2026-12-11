"""Captures shared by searches running at the same time, such as the elements of a wait."""

from collections.abc import Callable
from threading import Lock

import numpy as np


class SharedCaptures:
    """Hands out the captures of the screens to several searches, each search getting a capture newer than the one
    it searched before.

    A capture is taken only when the latest one of the screen is not newer than what the search already has: the
    searches that ask meanwhile wait for it and share it, rather than each capturing its own. A screen is captured by
    one search at a time.

    :param capture: Captures a screen by its number, as Driver.capture.
    """

    def __init__(self, capture: Callable[[int], np.ndarray]):
        self._capture = capture
        self._locks: dict[int, Lock] = {}
        self._locks_lock = Lock()
        self._latest: dict[int, tuple[int, np.ndarray]] = {}  # by screen: (rank of the capture, image)

    def grabber(self) -> Callable[[int], np.ndarray]:
        """Gives the captures to one search, thread or loop: each call for a screen returns a capture newer than the
        one this grabber returned before for it.

        :return: Gives the image of a screen by its number, as Driver.capture.
        """
        seen: dict[int, int] = {}

        def grab(screen: int) -> np.ndarray:
            rank, image = self._newer_than(screen, seen.get(screen, 0))
            seen[screen] = rank
            return image

        return grab

    def _newer_than(self, screen: int, rank: int) -> tuple[int, np.ndarray]:
        with self._lock_of(screen):
            latest = self._latest.get(screen)
            if latest is None or latest[0] <= rank:
                latest = ((latest[0] if latest else 0) + 1, self._capture(screen))
                self._latest[screen] = latest
            return latest

    def _lock_of(self, screen: int) -> Lock:
        with self._locks_lock:
            return self._locks.setdefault(screen, Lock())
