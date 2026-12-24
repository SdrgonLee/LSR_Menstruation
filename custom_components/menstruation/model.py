"""Data model and cycle calculations independent from Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Iterator

MIN_CYCLE_DAYS = 15
MAX_CYCLE_DAYS = 60
MAX_PERIOD_DAYS = 15
MAX_START_BACKDATE_DAYS = MAX_PERIOD_DAYS - 1
MAX_RECENT_INTERVALS = 6
MAX_CALENDAR_CYCLES = 60


class PeriodValidationError(ValueError):
    """A period date or range failed validation."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class PeriodRecord:
    """A recorded menstrual period."""

    start: date
    end: date | None = None
    ongoing: bool = False

    def to_dict(self) -> dict[str, str | bool | None]:
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat() if self.end else None,
            "ongoing": self.ongoing,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "PeriodRecord":
        return cls(
            date.fromisoformat(value["start"]),
            date.fromisoformat(value["end"]) if value.get("end") else None,
            bool(value.get("ongoing", False)),
        )


@dataclass(frozen=True, slots=True)
class Forecast:
    """The current or next calculated dates."""

    cycle_length: int
    next_period: date | None
    next_period_end: date | None
    ovulation: date | None
    fertile_start: date | None
    fertile_end: date | None


def validate_period_start(start: date, today: date) -> None:
    """Validate the start date selected for an ongoing period."""
    if start > today:
        raise PeriodValidationError(
            "start_in_future", "Start date cannot be in the future"
        )
    if (today - start).days > MAX_START_BACKDATE_DAYS:
        raise PeriodValidationError(
            "start_too_old",
            f"Start date can be at most {MAX_START_BACKDATE_DAYS} days in the past",
        )


def validate_period_record(start: date, end: date | None, today: date) -> None:
    """Validate one recorded period range."""
    if start > today:
        raise PeriodValidationError(
            "start_in_future", "Start date cannot be in the future"
        )
    if end is not None and end > today:
        raise PeriodValidationError(
            "end_in_future", "End date cannot be in the future"
        )
    if end is not None and end < start:
        raise PeriodValidationError(
            "end_before_start", "End date cannot be before start date"
        )
    if end is not None and (end - start).days >= MAX_PERIOD_DAYS:
        raise PeriodValidationError(
            "period_too_long",
            f"A recorded period cannot exceed {MAX_PERIOD_DAYS} days",
        )


def _recent_cycle_pairs(records: list[PeriodRecord]) -> list[tuple[date, date]]:
    """Return up to the last six plausible intervals between recorded starts."""
    starts = sorted({record.start for record in records})
    pairs = [
        (earlier, later)
        for earlier, later in zip(starts, starts[1:], strict=False)
        if MIN_CYCLE_DAYS <= (later - earlier).days <= MAX_CYCLE_DAYS
    ]
    return pairs[-MAX_RECENT_INTERVALS:]


def _round_half_up(total: int, count: int) -> int:
    """Round a positive rational number to the nearest integer, halves up."""
    return (2 * total + count) // (2 * count)


def measured_cycle_length(records: list[PeriodRecord]) -> int | None:
    """Return the measured cycle length, or None without a plausible interval."""
    pairs = _recent_cycle_pairs(records)
    if not pairs:
        return None
    intervals = [(later - earlier).days for earlier, later in pairs]
    return _round_half_up(sum(intervals), len(intervals))


def effective_cycle_length(records: list[PeriodRecord], fallback: int) -> int:
    """Use the measured cycle length, falling back to the configured value."""
    measured = measured_cycle_length(records)
    return measured if measured is not None else fallback


def cycle_records_used(records: list[PeriodRecord]) -> int:
    """Return how many record starts feed the recent cycle average."""
    return len({day for pair in _recent_cycle_pairs(records) for day in pair})


def cycle_intervals_used(records: list[PeriodRecord]) -> int:
    """Return how many intervals feed the recent cycle average."""
    return len(_recent_cycle_pairs(records))


def forecast(
    records: list[PeriodRecord],
    fallback_cycle: int,
    period_length: int,
    luteal_phase: int,
    today: date,
) -> Forecast:
    """Calculate the current/upcoming period and fertile window."""
    cycle = effective_cycle_length(records, fallback_cycle)
    if not records:
        return Forecast(cycle, None, None, None, None, None)

    last_start = max(record.start for record in records)
    period_start = last_start + timedelta(days=cycle)
    while period_start + timedelta(days=period_length) <= today:
        period_start += timedelta(days=cycle)

    fertile_ovulation = period_start - timedelta(days=luteal_phase)
    fertile_start = fertile_ovulation - timedelta(days=5)
    fertile_end = fertile_ovulation + timedelta(days=1)
    while fertile_end < today:
        fertile_ovulation += timedelta(days=cycle)
        fertile_start += timedelta(days=cycle)
        fertile_end += timedelta(days=cycle)

    return Forecast(
        cycle,
        period_start,
        period_start + timedelta(days=period_length - 1),
        fertile_ovulation,
        fertile_start,
        fertile_end,
    )


def is_period_day(today: date, records: list[PeriodRecord], period_length: int) -> bool:
    """Return whether today is in an explicitly recorded period."""
    for record in records:
        if record.ongoing and record.start <= today:
            return True
        end = record.end or record.start + timedelta(days=period_length - 1)
        if record.start <= today <= end:
            return True
    return False


def iter_predicted_periods(
    records: list[PeriodRecord],
    cycle_length: int,
    period_length: int,
    limit: int = MAX_CALENDAR_CYCLES,
    *,
    today: date | None = None,
) -> Iterator[tuple[date, date]]:
    """Yield current or upcoming predicted period ranges after the latest record."""
    if not records:
        return
    start = max(record.start for record in records) + timedelta(days=cycle_length)
    if today is not None:
        while start + timedelta(days=period_length) <= today:
            start += timedelta(days=cycle_length)
    for _ in range(limit):
        yield start, start + timedelta(days=period_length - 1)
        start += timedelta(days=cycle_length)


def iter_fertile_windows(
    records: list[PeriodRecord],
    cycle_length: int,
    luteal_phase: int,
    limit: int = MAX_CALENDAR_CYCLES,
    *,
    today: date | None = None,
) -> Iterator[tuple[date, date, date]]:
    """Yield current or upcoming fertile windows and ovulation dates."""
    if not records:
        return
    period_start = max(record.start for record in records) + timedelta(
        days=cycle_length
    )
    if today is not None:
        while (
            period_start
            - timedelta(days=luteal_phase)
            + timedelta(days=1)
            < today
        ):
            period_start += timedelta(days=cycle_length)
    for _ in range(limit):
        ovulation = period_start - timedelta(days=luteal_phase)
        yield ovulation - timedelta(days=5), ovulation + timedelta(days=1), ovulation
        period_start += timedelta(days=cycle_length)


def iter_fertile_segments(
    start: date, inclusive_end: date, ovulation: date
) -> Iterator[tuple[date, date]]:
    """Yield fertile-window ranges excluding the ovulation day."""
    before_end = ovulation - timedelta(days=1)
    if start <= before_end:
        yield start, min(before_end, inclusive_end)

    after_start = ovulation + timedelta(days=1)
    if after_start <= inclusive_end:
        yield max(after_start, start), inclusive_end
