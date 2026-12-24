"""Calendar event tests with lightweight Home Assistant stubs."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import integration_support as support  # noqa: E402

support.set_today(date(2026, 8, 15))
CALENDAR = support.load_component_module("calendar")
PeriodRecord = support.load_component_module("model").PeriodRecord


def make_runtime(
    records: list,
    *,
    language: str = "ko",
    cycle_length: int = 28,
    period_length: int = 5,
    luteal_phase: int = 14,
) -> SimpleNamespace:
    """Build the minimal runtime surface used by calendar entities."""
    return SimpleNamespace(
        entry=SimpleNamespace(entry_id="entry_1"),
        settings={"profile_name": "Test profile"},
        hass=SimpleNamespace(config=SimpleNamespace(language=language)),
        records=list(records),
        cycle_length=cycle_length,
        period_length=period_length,
        luteal_phase=luteal_phase,
    )


class CalendarTests(unittest.IsolatedAsyncioTestCase):
    """Verify event boundaries, localization and rolling event horizons."""

    async def asyncSetUp(self) -> None:
        support.set_today(date(2026, 8, 15))

    async def test_recorded_period_uses_exclusive_end(self) -> None:
        calendar = CALENDAR.RecordedPeriodCalendar(
            make_runtime([PeriodRecord(date(2026, 8, 10), date(2026, 8, 14))])
        )
        events = list(calendar._events())
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].start, date(2026, 8, 10))
        self.assertEqual(events[0].end, date(2026, 8, 15))
        self.assertEqual(events[0].summary, "생리")
        self.assertEqual(events[0].description, "기록된 생리 기간")
        self.assertIsNone(calendar.event)

    async def test_ongoing_period_extends_through_today(self) -> None:
        calendar = CALENDAR.RecordedPeriodCalendar(
            make_runtime([PeriodRecord(date(2026, 8, 13), ongoing=True)])
        )
        events = list(calendar._events())
        self.assertEqual(events[0].start, date(2026, 8, 13))
        self.assertEqual(events[0].end, date(2026, 8, 16))
        self.assertEqual(calendar.event, events[0])

    async def test_event_text_uses_language_and_english_fallback(self) -> None:
        runtime = make_runtime(
            [PeriodRecord(date(2026, 8, 10), date(2026, 8, 14))],
            language="en-US",
        )
        calendar = CALENDAR.RecordedPeriodCalendar(runtime)
        self.assertEqual(next(iter(calendar._events())).summary, "Period")
        runtime.hass.config.language = "fr"
        self.assertEqual(next(iter(calendar._events())).summary, "Period")

    async def test_predicted_calendar_skips_past_cycles_for_old_records(self) -> None:
        today = date(2026, 12, 24)
        support.set_today(today)
        calendar = CALENDAR.PredictedPeriodCalendar(
            make_runtime([PeriodRecord(date(2020, 1, 1))])
        )
        events = list(calendar._events())
        self.assertEqual(len(events), 60)
        self.assertGreater(events[0].end, today)
        self.assertGreater(events[-1].end, today)
        self.assertEqual(events[0].summary, "생리 예상")
        self.assertIsNotNone(calendar.event)
        self.assertGreater(calendar.event.end, today)

    async def test_predicted_calendar_is_empty_without_records(self) -> None:
        calendar = CALENDAR.PredictedPeriodCalendar(make_runtime([]))
        self.assertEqual(list(calendar._events()), [])
        self.assertIsNone(calendar.event)

    async def test_fertility_calendar_excludes_ovulation_day(self) -> None:
        calendar = CALENDAR.FertilityCalendar(
            make_runtime([PeriodRecord(date(2026, 8, 1), date(2026, 8, 5))])
        )
        events = list(calendar._events())
        self.assertEqual(
            [(event.start, event.end, event.summary) for event in events[:2]],
            [
                (date(2026, 8, 10), date(2026, 8, 15), "가임기"),
                (date(2026, 8, 16), date(2026, 8, 17), "가임기"),
            ],
        )
        ovulation = date(2026, 8, 15)
        for event in events[:2]:
            self.assertFalse(event.start <= ovulation < event.end)

    async def test_ovulation_calendar_has_one_day_event(self) -> None:
        calendar = CALENDAR.OvulationCalendar(
            make_runtime([PeriodRecord(date(2026, 8, 1), date(2026, 8, 5))])
        )
        events = list(calendar._events())
        self.assertEqual(events[0].start, date(2026, 8, 15))
        self.assertEqual(events[0].end, date(2026, 8, 16))
        self.assertEqual(events[0].summary, "배란일")

    async def test_async_get_events_honors_exclusive_boundaries(self) -> None:
        calendar = CALENDAR.RecordedPeriodCalendar(
            make_runtime([PeriodRecord(date(2026, 8, 1), date(2026, 8, 5))])
        )
        hass = object()
        included = await calendar.async_get_events(
            hass, datetime(2026, 8, 5), datetime(2026, 8, 6)
        )
        self.assertEqual(len(included), 1)
        at_exclusive_end = await calendar.async_get_events(
            hass, datetime(2026, 8, 6), datetime(2026, 8, 7)
        )
        self.assertEqual(at_exclusive_end, [])
        before_start = await calendar.async_get_events(
            hass, datetime(2026, 7, 31), datetime(2026, 8, 1)
        )
        self.assertEqual(before_start, [])

    async def test_update_handler_notifies_state_and_event_listeners(self) -> None:
        calendar = CALENDAR.RecordedPeriodCalendar(make_runtime([]))
        calendar._handle_update()
        self.assertEqual(calendar.state_write_count, 1)
        self.assertEqual(calendar.event_listener_updates, 1)


if __name__ == "__main__":
    unittest.main()
