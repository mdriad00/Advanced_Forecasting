"""Summarize validation checks and report diagnostic counts."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from heapq import nsmallest
from itertools import chain
from operator import attrgetter
from typing import TYPE_CHECKING

from .timestamps import Coverage, Resolution, TimezoneRules, Window

if TYPE_CHECKING:
    from .ingestion import ParsedInput

_EXAMPLE_LIMIT = 5


@dataclass(frozen=True, slots=True)
class Example:
    record_number: int
    column: str | None = None
    value: str | None = None


@dataclass(slots=True)
class Issue:
    code: str
    severity: str
    count: int = 0
    examples: list[Example] = field(default_factory=list)


@dataclass(slots=True)
class ColumnQuality:
    valid_count: int = 0
    invalid_count: int = 0
    missing_count: int = 0
    zero_count: int | None = None
    negative_count: int | None = None


@dataclass(slots=True)
class ValidationReport:
    input_path: str
    sha256: str | None
    row_count: int | None
    expected: Window
    observed_start: datetime | None
    observed_end: datetime | None
    resolved_interval_count: int | None
    missing_interval_count: int | None
    gap_interval_count: int | None
    duplicate_start_count: int | None
    out_of_order_count: int | None
    off_grid_count: int | None
    outside_window_count: int | None
    dst_end_difference_count: int | None
    column_quality: dict[str, ColumnQuality | None]
    column_rows_checked: int | None
    component_rows_checked: int | None
    parser_profile: dict[str, str]
    runtime: dict[str, str]
    timezone: dict[str, str]
    issues: dict[str, Issue] = field(default_factory=dict)
    skipped_checks: dict[str, str] = field(default_factory=dict)

    @property
    def has_errors(self) -> bool:
        return any(issue.severity == "error" for issue in self.issues.values())

    def add_issue(self, code: str, *, severity: str = "error", count: int = 1,
                  examples: Iterable[Example] = ()) -> None:
        if count:
            issue = self.issues.setdefault(code, Issue(code, severity))
            issue.count += count
            issue.examples = nsmallest(_EXAMPLE_LIMIT, chain(issue.examples, examples),
                                      key=attrgetter("record_number"))

    def add_records(self, code: str, records: list[int], severity: str = "error") -> None:
        self.add_issue(code, severity=severity, count=len(records), examples=(Example(n) for n in records))

    def to_json(self) -> str:
        """Serialize stable diagnostics with UTC labels and null unavailable measurements."""
        def utc_label(instant: datetime | None) -> str | None:
            return instant.isoformat().replace("+00:00", "Z") if instant is not None else None

        payload = asdict(self)
        payload["expected"] = {
            "start_utc": utc_label(self.expected.start), "end_utc": utc_label(self.expected.end),
            "interval_count": self.expected.interval_count,
        }
        payload["observed_start"] = utc_label(self.observed_start)
        payload["observed_end"] = utc_label(self.observed_end)
        payload["issues"] = [payload["issues"][code] for code in sorted(self.issues)]
        payload["has_errors"] = self.has_errors
        return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False)


def _check_columns(parsed: ParsedInput, headers: tuple[str, ...], report: ValidationReport) -> None:
    if not parsed.records:
        return
    counts = [ColumnQuality() for _ in headers[:2]] + [
        ColumnQuality(zero_count=0, negative_count=0) for _ in headers[2:]
    ]
    invalid_numeric = {(p.record_number, p.column) for p in parsed.problems if p.code == "invalid_numeric"}
    component_rows = 0
    for row in parsed.records:
        for label, count in zip((row.local_start, row.local_end), counts[:2]):
            if label is None:
                count.invalid_count += 1
            else:
                count.valid_count += 1
        for column, value, count in zip(headers[2:], row.hundredths, counts[2:]):
            if value is not None:
                count.valid_count += 1
                count.zero_count += (value == 0)
                count.negative_count += (value < 0)
            elif (row.number, column) in invalid_numeric:
                count.invalid_count += 1
            else:
                count.missing_count += 1
                report.add_issue("residual_load_missing", severity="warning",
                                 examples=[Example(row.number, column, "-")])

        grid, inclusive, pumping, _ = row.hundredths
        if grid is not None and grid <= 0:
            code = "zero_grid_load" if grid == 0 else "negative_grid_load"
            report.add_issue(code, severity="warning", examples=[Example(row.number, headers[2])])
        if grid is not None and inclusive is not None and pumping is not None:
            component_rows += 1
            if abs(inclusive - grid - pumping) > 1:
                report.add_issue("component_discrepancy", severity="warning", examples=[Example(row.number)])

    report.column_quality = dict(zip(headers, counts))
    report.component_rows_checked = component_rows


def _note_skipped_checks(report: ValidationReport, resolution: Resolution, valid_window: bool) -> None:
    """Flag whole-file checks that could not be completed, even if some rows were checked."""
    if report.column_rows_checked is None or report.column_rows_checked != report.row_count:
        report.skipped_checks["column_quality"] = "Not all source records were available with the required width."
    if report.component_rows_checked is None or report.component_rows_checked != report.row_count:
        report.skipped_checks["component_consistency"] = "Not all source records had valid component values."
    if not resolution.end_labels_checked or resolution.end_labels_checked != report.row_count:
        report.skipped_checks["end_label_convention"] = "Not all source records had parseable start and end labels."
    if not resolution.dst_end_labels_checked or resolution.dst_end_labels_checked != report.row_count:
        report.skipped_checks["dst_end_label_comparison"] = "Not all source records had comparable raw and UTC ends."
    if not report.resolved_interval_count or report.resolved_interval_count != report.row_count:
        for check in ("utc_uniqueness", "utc_order", "utc_grid_alignment"):
            report.skipped_checks[check] = "Not all source records had resolved UTC intervals."
    if report.gap_interval_count is None:
        report.skipped_checks["utc_gaps"] = "A complete sequence with on-grid UTC starts was unavailable."
    if report.missing_interval_count is None:
        report.skipped_checks["utc_coverage"] = (
            "Expected UTC bounds were invalid." if not valid_window
            else "A complete sequence of resolved UTC intervals was unavailable."
        )


def assess(input_path: str, parsed: ParsedInput, headers: tuple[str, ...], window: Window,
           resolution: Resolution, coverage: Coverage, rules: TimezoneRules,
           parser_profile: dict[str, str], runtime: dict[str, str]) -> ValidationReport:
    """Assemble column and interval diagnostics without changing any source records."""
    has_intervals = bool(resolution.intervals)
    has_rules = rules.zone is not None
    valid_window = window.interval_count is not None
    report = ValidationReport(
        input_path=input_path, sha256=parsed.sha256, row_count=parsed.row_count, expected=window,
        observed_start=coverage.observed_start, observed_end=coverage.observed_end,
        resolved_interval_count=len(resolution.intervals) if has_rules and parsed.records else None,
        missing_interval_count=coverage.missing_intervals, gap_interval_count=coverage.gap_intervals,
        duplicate_start_count=len(coverage.duplicates) if has_intervals else None,
        out_of_order_count=len(coverage.out_of_order) if has_intervals else None,
        off_grid_count=len(coverage.off_grid) if has_intervals else None,
        outside_window_count=len(coverage.outside_window) if has_intervals and valid_window else None,
        dst_end_difference_count=len(resolution.dst_end_differences) if resolution.dst_end_labels_checked else None,
        column_quality=dict.fromkeys(headers), column_rows_checked=len(parsed.records) if parsed.records else None,
        component_rows_checked=None, parser_profile=parser_profile, runtime=runtime,
        timezone={"zone": "Europe/Berlin", "source": rules.source, "version": rules.version},
    )
    for problem in parsed.problems:
        examples = [] if problem.record_number is None else [Example(problem.record_number, problem.column, problem.value)]
        report.add_issue(problem.code, examples=examples)
    if not valid_window:
        report.add_issue("invalid_coverage_bounds")
    if not has_rules:
        report.add_issue("timezone_rules_unavailable")
    for code, numbers in resolution.problems.items():
        report.add_records(code, numbers)
    report.add_records("dst_end_label_difference", resolution.dst_end_differences, "info")
    report.add_records("duplicate_utc_start", coverage.duplicates)
    report.add_records("out_of_order_utc_start", coverage.out_of_order)
    report.add_records("off_grid_utc_start", coverage.off_grid)
    report.add_records("utc_start_outside_window", coverage.outside_window)
    report.add_issue("utc_gap", count=coverage.gap_intervals or 0,
                     examples=(Example(n) for n in coverage.records_after_gap))
    report.add_issue("coverage_mismatch", count=coverage.missing_intervals or 0)
    _check_columns(parsed, headers, report)
    _note_skipped_checks(report, resolution, valid_window)
    return report
