"""Tests for cycle calculations without requiring Home Assistant."""

from datetime import date, timedelta
import importlib.util
from pathlib import Path
import sys
import unittest

MODEL_PATH = Path(__file__).parents[1] / "custom_components" / "menstruation" / "model.py"
SPEC = importlib.util.spec_from_file_location("menstruation_model", MODEL_PATH)
assert SPEC and SPEC.loader
MODEL = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODEL
SPEC.loader.exec_module(MODEL)

PeriodRecord = MODEL.PeriodRecord
PeriodValidationError = MODEL.PeriodValidationError
effective_cycle_length = MODEL.effective_cycle_length
measured_cycle_length = MODEL.measured_cycle_length
cycle_records_used = MODEL.cycle_records_used
cycle_intervals_used = MODEL.cycle_intervals_used
forecast = MODEL.forecast
is_period_day = MODEL.is_period_day
iter_fertile_windows = MODEL.iter_fertile_windows
iter_fertile_segments = MODEL.iter_fertile_segments
iter_predicted_periods = MODEL.iter_predicted_periods
validate_period_record = MODEL.validate_period_record
validate_period_start = MODEL.validate_period_start


class CycleCalculationTests(unittest.TestCase):
    """Verify prediction and calendar boundaries."""

    def test_fallback_with_one_record(self) -> None:
        result = forecast(
            [PeriodRecord(date(2026, 7, 1))], 28, 5, 14, date(2026, 7, 10)
        )
        self.assertEqual(result.cycle_length, 28)
        self.assertEqual(result.next_period, date(2026, 7, 29))
        self.assertEqual(result.next_period_end, date(2026, 8, 2))
        self.assertEqual(result.ovulation, date(2026, 7, 15))
        self.assertEqual(result.fertile_start, date(2026, 7, 10))
        self.assertEqual(result.fertile_end, date(2026, 7, 16))

    def test_recent_average_ignores_implausible_interval(self) -> None:
        records = [
            PeriodRecord(date(2026, 1, 1)),
            PeriodRecord(date(2026, 1, 29)),
            PeriodRecord(date(2026, 2, 26)),
            PeriodRecord(date(2026, 5, 1)),  # 64 days: ignored
            PeriodRecord(date(2026, 5, 30)),
        ]
        self.assertEqual(effective_cycle_length(records, 30), 28)

    def test_forecast_advances_past_missed_cycles(self) -> None:
        result = forecast(
            [PeriodRecord(date(2026, 1, 1))], 28, 5, 14, date(2026, 3, 1)
        )
        self.assertEqual(result.next_period, date(2026, 2, 26))
        self.assertEqual(result.next_period_end, date(2026, 3, 2))
        self.assertEqual(result.fertile_start, date(2026, 3, 7))
        self.assertEqual(result.ovulation, date(2026, 3, 12))

    def test_recorded_period_uses_explicit_or_default_end(self) -> None:
        self.assertTrue(
            is_period_day(date(2026, 8, 5), [PeriodRecord(date(2026, 8, 1))], 5)
        )
        self.assertFalse(
            is_period_day(date(2026, 8, 6), [PeriodRecord(date(2026, 8, 1))], 5)
        )
        self.assertTrue(
            is_period_day(
                date(2026, 8, 7),
                [PeriodRecord(date(2026, 8, 1), date(2026, 8, 7))],
                5,
            )
        )

    def test_ongoing_period_persists_and_remains_active(self) -> None:
        record = PeriodRecord(date(2026, 8, 1), ongoing=True)
        restored = PeriodRecord.from_dict(record.to_dict())
        self.assertEqual(restored, record)
        self.assertTrue(is_period_day(date(2026, 8, 15), [restored], 5))
        self.assertFalse(is_period_day(date(2026, 7, 31), [restored], 5))

    def test_old_record_storage_defaults_to_not_ongoing(self) -> None:
        restored = PeriodRecord.from_dict(
            {"start": "2026-08-01", "end": None}
        )
        self.assertFalse(restored.ongoing)

    def test_calendar_generators(self) -> None:
        records = [PeriodRecord(date(2026, 8, 1))]
        self.assertEqual(
            next(iter_predicted_periods(records, 28, 5)),
            (date(2026, 8, 29), date(2026, 9, 2)),
        )
        self.assertEqual(
            next(iter_fertile_windows(records, 28, 14)),
            (date(2026, 8, 10), date(2026, 8, 16), date(2026, 8, 15)),
        )
        self.assertEqual(
            list(
                iter_fertile_segments(
                    date(2026, 8, 10), date(2026, 8, 16), date(2026, 8, 15)
                )
            ),
            [
                (date(2026, 8, 10), date(2026, 8, 14)),
                (date(2026, 8, 16), date(2026, 8, 16)),
            ],
        )

    def test_no_records_has_no_dates(self) -> None:
        result = forecast([], 28, 5, 14, date(2026, 8, 15))
        self.assertIsNone(result.next_period)
        self.assertEqual(list(iter_predicted_periods([], 28, 5)), [])

    def test_period_record_validation(self) -> None:
        today = date(2026, 8, 15)
        validate_period_record(date(2026, 8, 11), date(2026, 8, 15), today)
        validate_period_record(date(2026, 7, 31), date(2026, 8, 14), today)
        with self.assertRaisesRegex(ValueError, "future") as start_error:
            validate_period_record(date(2026, 8, 16), None, today)
        self.assertEqual(start_error.exception.code, "start_in_future")
        with self.assertRaisesRegex(ValueError, "future") as end_error:
            validate_period_record(date(2026, 8, 11), date(2026, 8, 16), today)
        self.assertEqual(end_error.exception.code, "end_in_future")
        with self.assertRaisesRegex(ValueError, "before") as order_error:
            validate_period_record(date(2026, 8, 11), date(2026, 8, 10), today)
        self.assertEqual(order_error.exception.code, "end_before_start")
        with self.assertRaisesRegex(ValueError, "15 days") as length_error:
            validate_period_record(date(2026, 7, 31), date(2026, 8, 15), today)
        self.assertEqual(length_error.exception.code, "period_too_long")

    def test_pending_start_validation_allows_two_weeks_back(self) -> None:
        today = date(2026, 8, 15)
        validate_period_start(today, today)
        validate_period_start(date(2026, 8, 1), today)
        with self.assertRaises(PeriodValidationError) as too_old:
            validate_period_start(date(2026, 7, 31), today)
        self.assertEqual(too_old.exception.code, "start_too_old")
        with self.assertRaises(PeriodValidationError) as future:
            validate_period_start(date(2026, 8, 16), today)
        self.assertEqual(future.exception.code, "start_in_future")

    def test_measured_cycle_uses_half_up_rounding(self) -> None:
        intervals = [27, 28, 28, 29, 29, 30]  # mean 28.5
        start = date(2026, 1, 1)
        records = [PeriodRecord(start)]
        for interval in intervals:
            start += timedelta(days=interval)
            records.append(PeriodRecord(start))
        self.assertEqual(measured_cycle_length(records), 29)
        self.assertEqual(effective_cycle_length(records, 28), 29)

    def test_measured_cycle_is_unknown_without_plausible_interval(self) -> None:
        self.assertIsNone(measured_cycle_length([]))
        self.assertIsNone(measured_cycle_length([PeriodRecord(date(2026, 8, 1))]))
        self.assertIsNone(
            measured_cycle_length(
                [
                    PeriodRecord(date(2026, 8, 1)),
                    PeriodRecord(date(2026, 8, 14)),  # 13 days: ignored
                ]
            )
        )
        self.assertEqual(effective_cycle_length([], 31), 31)
        self.assertEqual(cycle_records_used([]), 0)
        self.assertEqual(cycle_intervals_used([]), 0)

    def test_cycle_average_uses_last_six_intervals(self) -> None:
        start = date(2026, 1, 1)
        records = [PeriodRecord(start)]
        for interval in [20, 21, 22, 23, 24, 25, 26, 27]:
            start += timedelta(days=interval)
            records.append(PeriodRecord(start))
        self.assertEqual(measured_cycle_length(records), 25)
        self.assertEqual(cycle_intervals_used(records), 6)
        self.assertEqual(cycle_records_used(records), 7)

    def test_calendar_horizon_skips_past_cycles_for_old_records(self) -> None:
        records = [PeriodRecord(date(2020, 1, 1))]
        today = date(2026, 12, 24)
        prediction = forecast(records, 28, 5, 14, today)
        periods = list(iter_predicted_periods(records, 28, 5, today=today))
        self.assertEqual(len(periods), 60)
        self.assertEqual(periods[0], (prediction.next_period, prediction.next_period_end))
        self.assertGreater(periods[-1][1], today)
        fertile = next(iter_fertile_windows(records, 28, 14, today=today))
        self.assertEqual(
            fertile,
            (
                prediction.fertile_start,
                prediction.fertile_end,
                prediction.ovulation,
            ),
        )


if __name__ == "__main__":
    unittest.main()
