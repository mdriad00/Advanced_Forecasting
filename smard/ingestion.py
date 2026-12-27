"""Parse the English SMARD actual-consumption CSV profile."""

import csv
import io
import platform
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from os import PathLike
from pathlib import Path

import pandas as pd

from .timestamps import Interval, check_coverage, expected_window, load_berlin_rules, resolve_intervals
from .validation import ValidationReport, assess

PARSER_PROFILE_ID = "smard-actual-consumption-en-quarter-hour"
PARSER_PROFILE_VERSION = "1"
HEADERS = (
    "Start date",
    "End date",
    "grid load [MWh] Original resolutions",
    "Grid load incl. hydro pumped storage [MWh] Original resolutions",
    "Hydro pumped storage [MWh] Original resolutions",
    "Residual load [MWh] Original resolutions",
)
NUMERIC_COLUMNS = HEADERS[2:]
_MONTHS = {name: i for i, name in enumerate(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), start=1
)}
_LABEL = re.compile(r"([A-Z][a-z]{2}) ([0-9]{1,2}), ([0-9]{4}) ([0-9]{1,2}):([0-9]{2}) (AM|PM)")
_MWH = re.compile(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)\.[0-9]{2}")


@dataclass(frozen=True, slots=True)
class ParseProblem:
    code: str
    record_number: int | None = None
    column: str | None = None
    value: str | None = None


@dataclass(frozen=True, slots=True)
class ParsedRecord:
    number: int
    start_label: str
    end_label: str
    local_start: datetime | None
    local_end: datetime | None
    hundredths: tuple[int | None, ...]


@dataclass(slots=True)
class ParsedInput:
    records: list[ParsedRecord] = field(default_factory=list)
    problems: list[ParseProblem] = field(default_factory=list)
    row_count: int | None = None
    sha256: str | None = None


def _parse_label(label: str) -> datetime:
    match = _LABEL.fullmatch(label)
    if not match:
        raise ValueError("Invalid SMARD date label")
    month, day, year, hour, minute, meridiem = match.groups()
    hour = int(hour)
    if month not in _MONTHS or not 1 <= hour <= 12:
        raise ValueError("Invalid SMARD month or clock hour")
    return datetime(int(year), _MONTHS[month], int(day), hour % 12 + 12 * (meridiem == "PM"), int(minute))


def _parse_hundredths(value: str) -> int:
    if not _MWH.fullmatch(value):
        raise ValueError("Invalid SMARD MWh value")
    return int(Decimal(value.replace(",", "").replace(".", "")))


def _parse_record(number: int, fields: list[str], problems: list[ParseProblem]) -> ParsedRecord:
    labels = []
    for column, value in zip(HEADERS[:2], fields[:2]):
        try:
            labels.append(_parse_label(value))
        except ValueError:
            labels.append(None)
            problems.append(ParseProblem("invalid_timestamp", number, column, value))

    values = []
    for column, value in zip(NUMERIC_COLUMNS, fields[2:]):
        if column == NUMERIC_COLUMNS[-1] and value == "-":
            values.append(None)
            continue
        try:
            values.append(_parse_hundredths(value))
        except ValueError:
            values.append(None)
            problems.append(ParseProblem("invalid_numeric", number, column, value))

    return ParsedRecord(number, fields[0], fields[1], labels[0], labels[1], tuple(values))


def _read_csv(path: Path) -> ParsedInput:
    """Read once in binary mode, then validate decoded CSV records in source order."""
    result = ParsedInput()
    try:
        raw = path.read_bytes()
    except (OSError, ValueError):  # Opening a path with an embedded NUL raises ValueError.
        result.problems.append(ParseProblem("unreadable_input"))
        return result
    result.sha256 = sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        result.problems.append(ParseProblem("invalid_encoding"))
        return result

    reader = csv.reader(io.StringIO(text, newline=""), delimiter=";", strict=True)
    header = None
    number = 0
    try:
        header = next(reader, None)
        if header is None:
            result.row_count = 0
            result.problems.append(ParseProblem("no_data_rows"))
            return result
        if tuple(header) != HEADERS:
            result.problems.append(ParseProblem("invalid_header"))
            return result
        for number, fields in enumerate(reader, start=1):
            if len(fields) != len(HEADERS):
                result.problems.append(ParseProblem("wrong_record_width", number, value=str(len(fields))))
            else:
                result.records.append(_parse_record(number, fields, result.problems))
    except csv.Error:
        # A syntax error leaves the unconsumed portion and total count unknown.
        result.problems.append(ParseProblem("invalid_csv", number + 1 if header is not None else None))
        return result

    result.row_count = number
    if not number:
        result.problems.append(ParseProblem("no_data_rows"))
    return result


@dataclass(frozen=True, slots=True)
class IngestionResult:
    report: ValidationReport
    frame: pd.DataFrame | None


def _mwh(hundredths: int | None) -> Decimal | None:
    if hundredths is None:
        return None
    sign, digits, _ = Decimal(hundredths).as_tuple()
    # Construct at scale two without rounding under the active Decimal context.
    return Decimal((sign, digits, -2))


def _frame(records: list[ParsedRecord], intervals: list[Interval]) -> pd.DataFrame:
    columns = {
        "source_record_number": pd.array([r.number for r in records], dtype="int64"),
        "Start date": pd.array([r.start_label for r in records], dtype="string"),
        "End date": pd.array([r.end_label for r in records], dtype="string"),
        "start_utc": pd.array([i.start_utc for i in intervals], dtype="datetime64[us, UTC]"),
        "end_utc": pd.array([i.end_utc for i in intervals], dtype="datetime64[us, UTC]"),
    }
    for index, name in enumerate(NUMERIC_COLUMNS):
        columns[name] = pd.Series((_mwh(r.hundredths[index]) for r in records), dtype=object)
    return pd.DataFrame(columns)


def ingest_smard(path: str | PathLike[str], expected_start_utc: str | datetime,
                 expected_end_utc: str | datetime) -> IngestionResult:
    """Validate one CSV against explicit UTC bounds and expose only a valid frame."""
    source = Path(path)
    parsed = _read_csv(source)
    window = expected_window(expected_start_utc, expected_end_utc)
    rules = load_berlin_rules()
    resolution = resolve_intervals(parsed.records, rules.zone)
    coverage = check_coverage(resolution.intervals, window, complete=parsed.row_count == len(resolution.intervals))
    report = assess(
        str(source), parsed, HEADERS, window, resolution, coverage, rules,
        parser_profile={"id": PARSER_PROFILE_ID, "version": PARSER_PROFILE_VERSION},
        runtime={"python_implementation": platform.python_implementation(),
                 "python_version": platform.python_version(), "pandas_version": pd.__version__},
    )
    frame = None if report.has_errors else _frame(parsed.records, resolution.intervals)
    return IngestionResult(report, frame)
