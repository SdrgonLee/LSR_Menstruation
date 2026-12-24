"""Sensor value and attribute tests with lightweight Home Assistant stubs."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import integration_support as support  # noqa: E402

support.set_today(date(2026, 8, 15))
SENSOR = support.load_component_module("sensor")
RUNTIME = support.load_component_module("runtime")
PeriodRecord = support.load_component_module("model").PeriodRecord


class FakeEntry:
    """Minimal config entry for sensor tests."""

    def __init__(self) -> None:
        self.entry_id = "entry_1"
        self.data = {
            "profile_name": "Test profile",
            "cycle_length": 28,
            "period_length": 5,
            "luteal_phase": 14,
        }
        self.options: dict[str, object] = {}


def make_runtime(
    records: list[PeriodRecord], *, language: str = "ko"
) -> RUNTIME.MenstruationRuntime:
    """Build a runtime with a controllable language."""
    hass = SimpleNamespace(
        config=SimpleNamespace(language=language), dispatched_signals=[]
    )
    runtime = RUNTIME.MenstruationRuntime(hass, FakeEntry())
    runtime.records = list(records)
    return runtime


def make_sensor(
    runtime: RUNTIME.MenstruationRuntime, key: str
) -> SENSOR.MenstruationSensor:
    """Create one sensor from its production description."""
    descriptions = {item.key: item for item in SENSOR.DESCRIPTIONS}
    return SENSOR.MenstruationSensor(runtime, descriptions[key])


def records_with_intervals(intervals: list[int]) -> list[PeriodRecord]:
    """Build sorted records with the requested start intervals."""
    start = date(2026, 1, 1)
    records = [PeriodRecord(start)]
    for interval in intervals:
        start += timedelta(days=interval)
        records.append(PeriodRecord(start))
    return records


class SensorTests(unittest.TestCase):
    """Verify measured cycle policy and localized sensor attributes."""

    def setUp(self) -> None:
        support.set_today(date(2026, 8, 15))

    def test_average_cycle_is_unknown_without_valid_interval(self) -> None:
        sensor = make_sensor(make_runtime([]), "average_cycle_length")
        self.assertIsNone(sensor.native_value)
        self.assertEqual(
            sensor.extra_state_attributes,
            {"intervals_used": 0, "configured_default": 28},
        )
        self.assertEqual(sensor.entity_description.icon, "mdi:calendar-sync")

    def test_average_cycle_uses_measured_value_and_interval_count(self) -> None:
        runtime = make_runtime(
            records_with_intervals([20, 21, 22, 23, 24, 25, 26, 27])
        )
        sensor = make_sensor(runtime, "average_cycle_length")
        self.assertEqual(sensor.native_value, 25)
        self.assertEqual(
            sensor.extra_state_attributes,
            {"intervals_used": 6, "configured_default": 28},
        )

    def test_next_period_reports_actual_records_used_and_localized_notice(self) -> None:
        records = records_with_intervals([27, 28, 28, 29, 29, 30])
        runtime = make_runtime(records)
        sensor = make_sensor(runtime, "next_period")
        prediction = runtime.forecast(date(2026, 8, 15))
        attributes = sensor.extra_state_attributes
        self.assertEqual(sensor.native_value, prediction.next_period)
        self.assertEqual(attributes["predicted_end"], prediction.next_period_end)
        self.assertEqual(attributes["records_used"], 7)
        self.assertEqual(
            attributes["medical_disclaimer"],
            "달력 기반 추정치이며 의료적 조언이나 피임 수단으로 사용할 수 없습니다.",
        )
        runtime.hass.config.language = "en-US"
        self.assertEqual(
            sensor.extra_state_attributes["medical_disclaimer"],
            "Calendar estimate only; not medical advice or contraception.",
        )

    def test_unrelated_sensor_has_no_extra_attributes(self) -> None:
        sensor = make_sensor(make_runtime([]), "ovulation")
        self.assertEqual(sensor.extra_state_attributes, {})


if __name__ == "__main__":
    unittest.main()
