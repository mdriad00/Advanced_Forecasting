"""Resolve SMARD local starts without using exported ends to localize intervals."""

from __future__ import annotations

import re
import struct
import zoneinfo
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from .ingestion import ParsedRecord

ZONE = "Europe/Berlin"
QUARTER_HOUR = timedelta(minutes=15)
_ISO_UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
                      r"(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|\+00:00)")
_RULE_READ_ERRORS = (OSError, ValueError, EOFError, struct.error)


@dataclass(frozen=True, slots=True)
class TimezoneRules:
    zone: ZoneInfo | None
    source: str = "unknown"
    version: str = "unknown"


def _system_version(directory: Path) -> str:
    try:
        with (directory / "tzdata.zi").open(encoding="utf-8") as metadata:
            match = re.match(r"# version (\S+)", metadata.readline())
    except (OSError, UnicodeError):
        return "unknown"
    return match[1] if match else "unknown"


def load_berlin_rules() -> TimezoneRules:
    """Load rules explicitly so reported provenance follows the rules actually used."""
    try:
        with files("tzdata.zoneinfo").joinpath(*ZONE.split("/")).open("rb") as source:
            zone = ZoneInfo.from_file(source, key=ZONE)
    except (ModuleNotFoundError, *_RULE_READ_ERRORS):
        pass
    else:
        try:
            package_version = version("tzdata")
        except PackageNotFoundError:
            package_version = "unknown"
        return TimezoneRules(zone, "tzdata", package_version)

    for path in zoneinfo.TZPATH:
        directory = Path(path)
        try:
            with (directory / ZONE).open("rb") as source:
                zone = ZoneInfo.from_file(source, key=ZONE)
        except _RULE_READ_ERRORS:
            continue
        return TimezoneRules(zone, "system", _system_version(directory))
    return TimezoneRules(None)


@dataclass(frozen=True, slots=True)
class Interval:
    record_number: int
    start_utc: datetime
    end_utc: datetime


@dataclass(slots=True)
class Resolution:
    intervals: list[Interval] = field(default_factory=list)
    problems: dict[str, list[int]] = field(default_factory=lambda: defaultdict(list))
    dst_end_differences: list[int] = field(default_factory=list)
    end_labels_checked: int = 0
    dst_end_labels_checked: int = 0


def _utc_candidates(local: datetime, zone: ZoneInfo) -> tuple[datetime, ...]:
    """Keep only folds that round-trip; ordinary labels produce one instant."""
    candidates = set()
    for fold in (0, 1):
        candidate = local.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if candidate.astimezone(zone).replace(tzinfo=None) == local:
            candidates.add(candidate)
    return tuple(sorted(candidates))


def _assign_repeated_hours(
    ambiguous: dict[date, list[tuple[ParsedRecord, tuple[datetime, ...]]]],
    starts: dict[int, datetime],
    problems: dict[str, list[int]],
) -> None:
    for day, entries in ambiguous.items():
        records = [record for record, _ in entries]
        expected = [datetime.combine(day, time(2, minute)) for minute in (0, 15, 30, 45)] * 2
        first = records[0].number
        if ([r.local_start for r in records] != expected
                or [r.number for r in records] != list(range(first, first + 8))):
            problems["unresolved_autumn_block"].extend(r.number for r in records)
            continue
        for index, (record, candidates) in enumerate(entries):
            starts[record.number] = candidates[index // 4]


def resolve_intervals(records: list[ParsedRecord], zone: ZoneInfo | None) -> Resolution:
    """Validate naïve end labels and resolve UTC intervals in source record order."""
    result = Resolution()
    starts: dict[int, datetime] = {}
    ambiguous: dict[date, list[tuple[ParsedRecord, tuple[datetime, ...]]]] = defaultdict(list)
    for record in records:
        local = record.local_start
        if local is None or zone is None:
            continue
        try:
            candidates = _utc_candidates(local, zone)
        except OverflowError:
            result.problems["timestamp_out_of_range"].append(record.number)
            continue
        if not candidates:
            result.problems["nonexistent_start"].append(record.number)
        elif len(candidates) == 1:
            starts[record.number] = candidates[0]
        else:
            ambiguous[local.date()].append((record, candidates))
    _assign_repeated_hours(ambiguous, starts, result.problems)

    for record in records:
        label_matches = False
        if record.local_start is not None and record.local_end is not None:
            result.end_labels_checked += 1
            try:
                label_matches = record.local_end == record.local_start + QUARTER_HOUR
            except OverflowError:
                pass  # No representable exported label can satisfy the convention.
            if not label_matches:
                result.problems["end_label_mismatch"].append(record.number)
        start = starts.get(record.number)
        if start is not None:
            try:
                end = start + QUARTER_HOUR
                if label_matches:
                    normalized_end = end.astimezone(zone).replace(tzinfo=None)
                    result.dst_end_labels_checked += 1
                    if record.local_end != normalized_end:
                        result.dst_end_differences.append(record.number)
                result.intervals.append(Interval(record.number, start, end))
            except OverflowError:
                result.problems["timestamp_out_of_range"].append(record.number)
    return result


def _on_grid(instant: datetime) -> bool:
    # pandas Timestamp is a datetime subclass with an additional nanosecond remainder.
    return instant.minute % 15 == instant.second == instant.microsecond == getattr(instant, "nanosecond", 0) == 0


def _utc_bound(value: str | datetime) -> datetime | None:
    if isinstance(value, str):
        if not _ISO_UTC.fullmatch(value):
            return None
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if isinstance(value, datetime) and value.utcoffset() == timedelta(0):
        return value.replace(tzinfo=UTC)
    return None


@dataclass(frozen=True, slots=True)
class Window:
    start: datetime | None
    end: datetime | None

    @property
    def interval_count(self) -> int | None:
        if self.start is None or self.end is None:
            return None
        if self.start >= self.end or not (_on_grid(self.start) and _on_grid(self.end)):
            return None
        return (self.end - self.start) // QUARTER_HOUR


def expected_window(start: str | datetime, end: str | datetime) -> Window:
    """Interpret explicit UTC bounds; an invalid window has no interval count."""
    return Window(_utc_bound(start), _utc_bound(end))


@dataclass(slots=True)
class Coverage:
    observed_start: datetime | None = None
    observed_end: datetime | None = None
    missing_intervals: int | None = None
    gap_intervals: int | None = None
    records_after_gap: list[int] = field(default_factory=list)
    duplicates: list[int] = field(default_factory=list)
    out_of_order: list[int] = field(default_factory=list)
    off_grid: list[int] = field(default_factory=list)
    outside_window: list[int] = field(default_factory=list)


def check_coverage(intervals: list[Interval], window: Window, *, complete: bool) -> Coverage:
    """Check resolved rows in place. Count missing slots without building an expected grid."""
    result = Coverage()
    if not intervals:
        return result

    result.observed_start = min(i.start_utc for i in intervals)
    result.observed_end = max(i.end_utc for i in intervals)
    seen = set()
    grid = {}
    previous = None
    for interval in intervals:
        instant, number = interval.start_utc, interval.record_number
        if instant in seen:
            result.duplicates.append(number)
        seen.add(instant)
        if previous is not None and instant < previous:
            result.out_of_order.append(number)
        if _on_grid(instant):
            grid.setdefault(instant, number)
        else:
            result.off_grid.append(number)
        previous = instant

    # Unresolved rows could occupy missing slots; do not infer gaps from a partial parse.
    if complete and grid:
        first, last = min(grid), max(grid)
        result.gap_intervals = (last - first) // QUARTER_HOUR + 1 - len(grid)
        if result.gap_intervals:
            result.records_after_gap = [
                number for instant, number in grid.items()
                if instant != first and instant - QUARTER_HOUR not in grid
            ]
    if (expected := window.interval_count) is not None:
        result.outside_window = [i.record_number for i in intervals
                                 if not window.start <= i.start_utc < window.end]
        if complete:
            result.missing_intervals = expected - sum(window.start <= instant < window.end for instant in grid)
    return result
