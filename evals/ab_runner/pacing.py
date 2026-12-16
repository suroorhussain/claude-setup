"""Hold new runs back when the plan's usage windows are nearly used.

Every run reports how much of the five-hour and the seven-day window the
account has used, and when each resets. The account is shared with the
developer's own sessions, so the runner leaves part of each window free.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from evals.ab_runner.trace import Trace

logger = logging.getLogger(__name__)

FIVE_HOUR = "five_hour"
SEVEN_DAY = "seven_day"
RESET_MARGIN_SECONDS = 90.0


class OutOfRoomError(Exception):
    """No further run may start; the message says which limit was met."""


@dataclass(frozen=True)
class Limits:
    """Where to stop starting runs. None switches a limit off.

    Attributes:
        window_share: share of the five-hour window, 0 to 1. At or above
            it, new runs wait for the window to reset.
        week_share: share of the seven-day window. At or above it, no new
            run starts.
        stop_at: time, in seconds since the epoch, after which no new run
            starts.
    """

    window_share: float | None = None
    week_share: float | None = None
    stop_at: float | None = None


@dataclass(frozen=True)
class Reading:
    """One window as a run reported it."""

    share: float
    resets_at: float


class Pacer:
    """Shared by every worker: `record` after a run, `wait_for_room` before."""

    def __init__(
        self,
        limits: Limits,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._limits = limits
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._seen: dict[str, Reading] = {}

    def record(self, trace: Trace) -> None:
        """Keep the newest reading of each window a run reported."""
        with self._lock:
            for name in (FIVE_HOUR, SEVEN_DAY):
                reading = _reading(trace.usage_windows.get(name))
                if reading:
                    self._seen[name] = reading

    def wait_for_room(self) -> None:
        """Return when a run may start, sleeping through a full window.

        Raises:
            OutOfRoomError: the stop time has passed, the week's share is
                used, or the window resets only after the stop time.
        """
        while True:
            wake = self._next_start()
            if wake is None:
                return
            logger.warning(
                "five-hour window at its share; waiting %.0f seconds",
                wake - self._clock(),
            )
            self._sleep(max(wake - self._clock(), 0.0))

    def _next_start(self) -> float | None:
        """None when a run may start now, else the time to try again."""
        now, stop_at = self._clock(), self._limits.stop_at
        if stop_at is not None and now >= stop_at:
            raise OutOfRoomError("the stop time has passed")
        if self._over(SEVEN_DAY, self._limits.week_share, now):
            raise OutOfRoomError("the seven-day window is at its share")
        if not self._over(FIVE_HOUR, self._limits.window_share, now):
            return None
        wake = self._seen[FIVE_HOUR].resets_at + RESET_MARGIN_SECONDS
        if stop_at is not None and wake >= stop_at:
            raise OutOfRoomError(
                "the five-hour window is at its share and resets after the "
                "stop time"
            )
        return wake

    def _over(self, name: str, share: float | None, now: float) -> bool:
        """A reading counts only until its window resets."""
        with self._lock:
            reading = self._seen.get(name)
        if share is None or reading is None:
            return False
        return reading.share >= share and now < reading.resets_at


def _reading(window: object) -> Reading | None:
    if not isinstance(window, dict):
        return None
    share, resets_at = window.get("utilization"), window.get("resetsAt")
    if not isinstance(share, (int, float)) or not isinstance(
        resets_at, (int, float)
    ):
        return None
    return Reading(float(share), float(resets_at))
