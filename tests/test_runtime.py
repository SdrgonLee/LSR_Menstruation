"""Runtime persistence and validation tests with lightweight HA stubs."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import sys
import unittest

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import integration_support as support  # noqa: E402

support.set_today(date(2026, 8, 15))
MODEL = support.load_component_module("model")
RUNTIME = support.load_component_module("runtime")
PeriodRecord = MODEL.PeriodRecord
MenstruationRuntime = RUNTIME.MenstruationRuntime
ServiceValidationError = support.ServiceValidationError


class FakeHass:
    """Minimal hass carrying dispatcher signals."""

    def __init__(self) -> None:
        self.dispatched_signals: list[str] = []


class FakeEntry:
    """Minimal config entry for one profile."""

    def __init__(self, **overrides: object) -> None:
        self.entry_id = "entry_1"
        self.title = "Test profile"
        self.data = {
            "profile_name": "Test profile",
            "cycle_length": 28,
            "period_length": 5,
            "luteal_phase": 14,
            **overrides,
        }
        self.options: dict[str, object] = {}


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    """Verify runtime defaults, validation, persistence and cleanup."""

    async def asyncSetUp(self) -> None:
        support.set_today(date(2026, 8, 15))
        support.FakeStore.reset()
        self.hass = FakeHass()
        self.entry = FakeEntry()
        self.runtime = MenstruationRuntime(self.hass, self.entry)
        await self.runtime.async_load()

    def assert_service_error(self, key: str, callback, *args) -> None:
        with self.assertRaises(ServiceValidationError) as context:
            callback(*args)
        self.assertEqual(context.exception.translation_domain, "menstruation")
        self.assertEqual(context.exception.translation_key, key)

    async def test_initial_form_defaults_to_completed_past_range(self) -> None:
        self.assertEqual(self.runtime.record_start, date(2026, 8, 10))
        self.assertEqual(self.runtime.record_end, date(2026, 8, 14))
        self.assertEqual(self.runtime.pending_start, date(2026, 8, 15))

    async def test_async_record_rejects_future_end(self) -> None:
        with self.assertRaises(ServiceValidationError) as context:
            await self.runtime.async_record(date(2026, 8, 15), date(2026, 8, 16))
        self.assertEqual(context.exception.translation_key, "end_in_future")
        self.assertEqual(self.runtime.records, [])
        self.assertEqual(support.FakeStore.data_by_key, {})
        self.assertEqual(self.hass.dispatched_signals, [])

    async def test_async_record_saves_and_replaces_completed_record(self) -> None:
        await self.runtime.async_record(date(2026, 8, 1), date(2026, 8, 5))
        await self.runtime.async_record(date(2026, 8, 1), date(2026, 8, 4))
        self.assertEqual(
            self.runtime.records,
            [PeriodRecord(date(2026, 8, 1), date(2026, 8, 4))],
        )
        self.assertEqual(len(self.hass.dispatched_signals), 2)
        saved = support.FakeStore.data_by_key["menstruation.entry_1"]
        self.assertEqual(saved["records"][0]["end"], "2026-08-04")

    async def test_async_record_rejects_replacing_ongoing_record(self) -> None:
        self.runtime.set_pending_start(date(2026, 8, 13))
        await self.runtime.async_start_period()
        saved_count = len(support.FakeStore.instances[-1].saved)
        with self.assertRaises(ServiceValidationError) as context:
            await self.runtime.async_record(date(2026, 8, 13), date(2026, 8, 15))
        self.assertEqual(
            context.exception.translation_key, "ongoing_replace_forbidden"
        )
        ongoing = self.runtime.ongoing_record
        self.assertIsNotNone(ongoing)
        self.assertTrue(ongoing.ongoing)
        self.assertEqual(len(support.FakeStore.instances[-1].saved), saved_count)

    async def test_pending_start_backdates_ongoing_period(self) -> None:
        self.runtime.set_pending_start(date(2026, 8, 13))
        self.assertEqual(self.runtime.pending_start, date(2026, 8, 13))
        await self.runtime.async_start_period()
        self.assertEqual(
            self.runtime.records,
            [PeriodRecord(date(2026, 8, 13), ongoing=True)],
        )
        self.assertEqual(self.runtime.pending_start, date(2026, 8, 15))
        self.assertEqual(len(self.hass.dispatched_signals), 2)

    async def test_end_period_uses_current_date(self) -> None:
        self.runtime.set_pending_start(date(2026, 8, 13))
        await self.runtime.async_start_period()
        support.set_today(date(2026, 8, 17))
        await self.runtime.async_end_period()
        self.assertEqual(
            self.runtime.records,
            [PeriodRecord(date(2026, 8, 13), date(2026, 8, 17))],
        )
        self.assertIsNone(self.runtime.ongoing_record)

    async def test_pending_start_limits_and_rollover(self) -> None:
        self.runtime.set_pending_start(date(2026, 8, 1))
        self.assertEqual(self.runtime.pending_start, date(2026, 8, 1))
        self.assert_service_error(
            "start_too_old", self.runtime.set_pending_start, date(2026, 7, 31)
        )
        self.assert_service_error(
            "start_in_future", self.runtime.set_pending_start, date(2026, 8, 16)
        )
        self.runtime.set_pending_start(date(2026, 8, 15))
        support.set_today(date(2026, 8, 16))
        self.assertEqual(self.runtime.pending_start, date(2026, 8, 16))

    async def test_start_period_revalidates_pending_date(self) -> None:
        self.runtime.set_pending_start(date(2026, 8, 13))
        support.set_today(date(2026, 8, 28))
        with self.assertRaises(ServiceValidationError) as context:
            await self.runtime.async_start_period()
        self.assertEqual(context.exception.translation_key, "start_too_old")
        self.assertEqual(self.runtime.records, [])

    async def test_end_period_validates_duration(self) -> None:
        with self.assertRaises(ServiceValidationError) as no_ongoing:
            await self.runtime.async_end_period()
        self.assertEqual(no_ongoing.exception.translation_key, "no_ongoing_period")

        self.runtime.records = [PeriodRecord(date(2026, 7, 31), ongoing=True)]
        with self.assertRaises(ServiceValidationError) as too_long:
            await self.runtime.async_end_period()
        self.assertEqual(too_long.exception.translation_key, "period_too_long")
        self.assertIsNotNone(self.runtime.ongoing_record)

        self.runtime.records = [PeriodRecord(date(2026, 8, 1), ongoing=True)]
        await self.runtime.async_end_period()
        self.assertEqual(
            self.runtime.records,
            [PeriodRecord(date(2026, 8, 1), date(2026, 8, 15))],
        )

    async def test_set_record_start_keeps_duration_and_clamps_to_today(self) -> None:
        self.runtime.set_record_start(date(2026, 8, 14))
        self.assertEqual(self.runtime.record_start, date(2026, 8, 14))
        self.assertEqual(self.runtime.record_end, date(2026, 8, 15))
        self.assert_service_error(
            "start_in_future",
            self.runtime.set_record_start,
            date(2026, 8, 16),
        )
        self.assertEqual(self.runtime.record_start, date(2026, 8, 14))
        self.assertEqual(self.runtime.record_end, date(2026, 8, 15))

        other = MenstruationRuntime(self.hass, FakeEntry())
        other.set_record_start(date(2026, 8, 3))
        self.assertEqual(other.record_start, date(2026, 8, 3))
        self.assertEqual(other.record_end, date(2026, 8, 7))

    async def test_set_record_end_validates_and_keeps_value_on_error(self) -> None:
        self.runtime.set_record_end(date(2026, 8, 15))
        self.assertEqual(self.runtime.record_end, date(2026, 8, 15))
        self.assert_service_error(
            "end_in_future",
            self.runtime.set_record_end,
            date(2026, 8, 16),
        )
        self.assertEqual(self.runtime.record_end, date(2026, 8, 15))
        self.assert_service_error(
            "end_before_start",
            self.runtime.set_record_end,
            date(2026, 8, 9),
        )
        self.assertEqual(self.runtime.record_end, date(2026, 8, 15))

    async def test_async_delete_and_store_cleanup(self) -> None:
        await self.runtime.async_record(date(2026, 8, 1), date(2026, 8, 5))
        self.assertTrue(await self.runtime.async_delete(date(2026, 8, 1)))
        self.assertFalse(await self.runtime.async_delete(date(2026, 8, 1)))
        self.assertEqual(self.runtime.records, [])
        await RUNTIME.async_remove_stored_data(self.hass, "entry_1")
        self.assertNotIn("menstruation.entry_1", support.FakeStore.data_by_key)
        self.assertIn("menstruation.entry_1", support.FakeStore.removed_keys)

    async def test_async_load_sorts_and_supports_legacy_records(self) -> None:
        support.FakeStore.data_by_key["menstruation.entry_1"] = {
            "records": [
                {"start": "2026-08-05", "end": "2026-08-09"},
                {"start": "2026-08-01", "end": None},
            ]
        }
        loaded = MenstruationRuntime(self.hass, self.entry)
        await loaded.async_load()
        self.assertEqual(
            loaded.records,
            [
                PeriodRecord(date(2026, 8, 1)),
                PeriodRecord(date(2026, 8, 5), date(2026, 8, 9)),
            ],
        )
        self.assertFalse(loaded.records[0].ongoing)


if __name__ == "__main__":
    unittest.main()
