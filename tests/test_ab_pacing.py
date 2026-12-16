"""Tests for holding runs back when a usage window is nearly used."""

from __future__ import annotations

import unittest

from ab_support import as_lines, quiet_logging, result_event
from evals.ab_runner.pacing import Limits, OutOfRoomError, Pacer
from evals.ab_runner.trace import Trace, parse_trace

NOON = 1_000_000.0
HOUR = 3600.0


def reported(window: float, week: float, resets_in: float = HOUR) -> Trace:
    """A finished run that reported these shares of the two windows."""
    windows = {
        "five_hour": {"utilization": window, "resetsAt": NOON + resets_in},
        "seven_day": {"utilization": week, "resetsAt": NOON + 24 * HOUR},
    }
    event = {
        "type": "rate_limit_event",
        "rate_limit_info": {"unifiedWindows": windows},
    }
    return parse_trace(as_lines([event, result_event("done")]))


class PacerTest(unittest.TestCase):
    def setUp(self) -> None:
        quiet_logging(self)
        self.now = NOON
        self.slept: list[float] = []

    def pacer(self, limits: Limits) -> Pacer:
        return Pacer(limits, clock=lambda: self.now, sleep=self.sleep)

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def test_a_run_starts_at_once_below_the_share_or_with_no_reading(
        self,
    ) -> None:
        pacer = self.pacer(Limits(window_share=0.85, week_share=0.9))
        pacer.wait_for_room()
        pacer.record(reported(0.84, 0.5))
        pacer.wait_for_room()
        self.assertEqual(self.slept, [])

    def test_a_full_window_is_waited_out_until_just_after_its_reset(
        self,
    ) -> None:
        pacer = self.pacer(Limits(window_share=0.85))
        pacer.record(reported(0.85, 0.5))
        pacer.wait_for_room()
        self.assertEqual(self.slept, [HOUR + 90.0])

    def test_a_reading_from_a_window_that_has_reset_is_ignored(self) -> None:
        pacer = self.pacer(Limits(window_share=0.85, week_share=0.9))
        pacer.record(reported(0.99, 0.5))
        self.now = NOON + HOUR
        pacer.wait_for_room()
        self.assertEqual(self.slept, [])

    def test_the_newest_reading_replaces_the_earlier_one(self) -> None:
        pacer = self.pacer(Limits(window_share=0.85))
        pacer.record(reported(0.2, 0.5))
        pacer.record(reported(0.9, 0.5))
        pacer.wait_for_room()
        self.assertEqual(self.slept, [HOUR + 90.0])

    def test_a_used_up_week_stops_every_new_run(self) -> None:
        pacer = self.pacer(Limits(week_share=0.9))
        pacer.record(reported(0.1, 0.9))
        with self.assertRaisesRegex(OutOfRoomError, "seven-day"):
            pacer.wait_for_room()

    def test_no_run_starts_after_the_stop_time(self) -> None:
        pacer = self.pacer(Limits(stop_at=NOON))
        with self.assertRaisesRegex(OutOfRoomError, "stop time has passed"):
            pacer.wait_for_room()
        self.pacer(Limits(stop_at=NOON + 1)).wait_for_room()

    def test_a_window_that_resets_after_the_stop_time_is_not_waited_for(
        self,
    ) -> None:
        pacer = self.pacer(Limits(window_share=0.85, stop_at=NOON + HOUR))
        pacer.record(reported(0.9, 0.5))
        with self.assertRaisesRegex(OutOfRoomError, "resets after"):
            pacer.wait_for_room()
        self.assertEqual(self.slept, [])

    def test_limits_that_are_switched_off_never_hold_a_run(self) -> None:
        pacer = self.pacer(Limits())
        pacer.record(reported(1.0, 1.0))
        pacer.wait_for_room()
        self.assertEqual(self.slept, [])

    def test_a_reading_without_its_numbers_is_ignored(self) -> None:
        event = {
            "type": "rate_limit_event",
            "rate_limit_info": {"unifiedWindows": {"five_hour": {}}},
        }
        pacer = self.pacer(Limits(window_share=0.0))
        pacer.record(parse_trace(as_lines([event])))
        pacer.record(parse_trace(as_lines([{"type": "rate_limit_event"}])))
        pacer.wait_for_room()
        self.assertEqual(self.slept, [])


if __name__ == "__main__":
    unittest.main()
