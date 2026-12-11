import threading
import time

import numpy as np

from guimauve.detection.shared_captures import SharedCaptures


class Screens:
    """Captures whose image tells their rank, screen by screen, counting the captures running at the same time."""

    def __init__(self, delay: float = 0.0):
        self.delay = delay
        self.calls: list[int] = []
        self._lock = threading.Lock()
        self.running = self.most = 0

    def capture(self, screen: int) -> np.ndarray:
        with self._lock:
            self.calls.append(screen)
            rank = self.calls.count(screen)
            self.running += 1
            self.most = max(self.most, self.running)
        time.sleep(self.delay)
        with self._lock:
            self.running -= 1
        return np.full((2, 2), rank)


def rank(image: np.ndarray) -> int:
    return int(image[0, 0])


def test_first_search_captures_the_screen():
    screens = Screens()

    assert rank(SharedCaptures(screens.capture).grabber()(1)) == 1
    assert screens.calls == [1]


def test_each_search_gets_a_newer_capture():
    screens = Screens()
    grab = SharedCaptures(screens.capture).grabber()

    assert [rank(grab(1)) for _ in range(3)] == [1, 2, 3]


def test_a_capture_newer_than_what_a_search_has_is_shared():
    screens = Screens()
    captures = SharedCaptures(screens.capture)
    first, second = captures.grabber(), captures.grabber()

    assert rank(first(1)) == 1
    assert rank(second(1)) == 1  # newer than nothing: shared
    assert rank(second(1)) == 2  # second has searched 1: a new capture
    assert rank(first(1)) == 2  # newer than what first has: shared
    assert screens.calls == [1, 1]


def test_screens_are_captured_apart():
    screens = Screens()
    grab = SharedCaptures(screens.capture).grabber()

    assert (rank(grab(1)), rank(grab(2)), rank(grab(1))) == (1, 1, 2)
    assert screens.calls == [1, 2, 1]


def test_searches_asking_at_once_share_one_capture():
    screens = Screens(delay=0.05)
    captures = SharedCaptures(screens.capture)
    grabbers = [captures.grabber() for _ in range(4)]
    got: list[int] = []

    threads = [threading.Thread(target=lambda grab=grab: got.append(rank(grab(1)))) for grab in grabbers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    assert got == [1, 1, 1, 1]
    assert screens.calls == [1]
    assert screens.most == 1
