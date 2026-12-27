from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files
from zoneinfo import ZoneInfo

import pytest

from smard import timestamps
from smard.ingestion import ParsedRecord
from smard.timestamps import QUARTER_HOUR, check_coverage, expected_window, resolve_intervals


def records(*labels):
    result = []
    for number, label in enumerate(labels, 1):
        local = datetime.fromisoformat(label)
        end = local + QUARTER_HOUR
        result.append(ParsedRecord(number, label, end.isoformat(), local, end, ()))
    return result


@pytest.fixture
def berlin():
    return ZoneInfo("Europe/Berlin")


def test_ordinary_start_and_end(berlin):
    result = resolve_intervals(records("2021-01-01T00:00"), berlin)
    interval, = result.intervals
    assert interval.start_utc.isoformat() == "2020-12-31T23:00:00+00:00"
    assert interval.end_utc.isoformat() == "2020-12-31T23:15:00+00:00"
    assert not result.problems
    assert not result.dst_end_differences


def test_spring_end_label_is_not_the_actual_end(berlin):
    source = records("2021-03-28T01:45", "2021-03-28T03:00")
    result = resolve_intervals(source, berlin)
    first, second = result.intervals
    assert first.start_utc.isoformat() == "2021-03-28T00:45:00+00:00"
    assert first.end_utc == second.start_utc == datetime.fromisoformat("2021-03-28T01:00Z")
    assert first.end_utc.astimezone(berlin).isoformat() == "2021-03-28T03:00:00+02:00"
    assert source[0].end_label == "2021-03-28T02:00:00"
    assert result.dst_end_differences == [1]
    assert not result.problems


AUTUMN_BLOCK = tuple(f"2021-10-31T02:{minute:02}" for minute in (0, 15, 30, 45))


def test_autumn_blocks_follow_source_order(berlin):
    source = records(*AUTUMN_BLOCK, *AUTUMN_BLOCK)
    result = resolve_intervals(source, berlin)
    expected = [datetime.fromisoformat("2021-10-31T00:00Z") + i * QUARTER_HOUR for i in range(9)]
    assert [i.start_utc for i in result.intervals] == expected[:-1]
    assert [i.end_utc for i in result.intervals] == expected[1:]
    assert result.intervals[3].end_utc.astimezone(berlin).isoformat() == "2021-10-31T02:00:00+01:00"
    assert source[3].end_label == "2021-10-31T03:00:00"
    assert result.dst_end_differences == [4]
    assert not result.problems


@pytest.mark.parametrize("labels", [
    AUTUMN_BLOCK,
    AUTUMN_BLOCK + AUTUMN_BLOCK[:-1],
    AUTUMN_BLOCK + AUTUMN_BLOCK[::-1],
    AUTUMN_BLOCK + ("2021-10-31T03:00",) + AUTUMN_BLOCK,
    AUTUMN_BLOCK * 3,
])
def test_incomplete_or_ambiguous_autumn_blocks_are_not_guessed(berlin, labels):
    result = resolve_intervals(records(*labels), berlin)
    assert result.problems["unresolved_autumn_block"] == [
        n for n, label in enumerate(labels, 1) if "T02:" in label
    ]
    assert all("T02:" not in i.start_utc.astimezone(berlin).isoformat() for i in result.intervals)


def test_nonexistent_start_is_rejected(berlin):
    result = resolve_intervals(records("2021-03-28T02:15"), berlin)
    assert result.problems == {"nonexistent_start": [1]}
    assert not result.intervals


def test_end_label_must_match_local_convention(berlin):
    row = ParsedRecord(1, "raw start", "raw end", datetime(2021, 3, 28, 1, 45), datetime(2021, 3, 28, 3), ())
    result = resolve_intervals([row], berlin)
    assert result.problems == {"end_label_mismatch": [1]}
    assert result.intervals[0].end_utc == datetime.fromisoformat("2021-03-28T01:00Z")
    assert not result.dst_end_differences


@pytest.mark.parametrize("start,end", [
    ("2020-12-31T23:00", "2021-01-01T00:00Z"),
    ("2021-01-01T00:00+01:00", "2021-01-01T00:00Z"),
    ("2020-12-31T23:01Z", "2021-01-01T00:00Z"),
    ("2020-12-31T23:00Z", "2021-01-01T00:00:01Z"),
    ("2020-12-31T23:00Z", "2021-01-01T00:00:00.1Z"),
    ("2020-12-31T23:00Z", "2020-12-31T23:00Z"),
    ("2020-12-31T23:00Z", "2020-12-31T22:00Z"),
    ("2020-02-31T23:00Z", "2021-01-01T00:00Z"),
    (datetime(2020, 12, 31, 23), "2021-01-01T00:00Z"),
])
def test_invalid_coverage_bounds(start, end):
    assert expected_window(start, end).interval_count is None


@pytest.mark.parametrize("minutes,missing,gaps,duplicate,reordered,off_grid,outside", [
    ((0, 15, 30, 45), 0, 0, [], [], [], []),
    ((0, 30, 45), 1, 1, [], [], [], []),
    ((0, 45), 2, 2, [], [], [], []),
    ((0, 15, 15, 30, 45), 0, 0, [3], [], [], []),
    ((0, 30, 15, 45), 0, 0, [], [3], [], []),
    ((0, 15, 29, 45), 1, 1, [], [], [3], []),
    ((15, 30, 45), 1, 0, [], [], [], []),
    ((0, 15, 30), 1, 0, [], [], [], []),
    ((0, 15, 30, 45, 60), 0, 0, [], [], [], [5]),
])
def test_coverage_checks_are_independent(berlin, minutes, missing, gaps, duplicate, reordered, off_grid, outside):
    result = resolve_intervals(records(*(f"2021-01-01T{m // 60:02}:{m % 60:02}" for m in minutes)), berlin)
    assert not result.problems
    window = expected_window("2020-12-31T23:00:00+00:00", "2021-01-01T00:00Z")
    assert window.interval_count == 4
    coverage = check_coverage(result.intervals, window, complete=True)
    assert coverage.missing_intervals == missing
    assert coverage.gap_intervals == gaps
    assert bool(coverage.records_after_gap) == bool(gaps)
    assert coverage.duplicates == duplicate
    assert coverage.out_of_order == reordered
    assert coverage.off_grid == off_grid
    assert coverage.outside_window == outside


def test_unknown_starts_do_not_count_as_gaps(berlin):
    intervals = resolve_intervals(records("2021-01-01T00:00", "2021-01-01T00:30"), berlin).intervals
    window = expected_window("2020-12-31T23:00Z", "2020-12-31T23:45Z")
    coverage = check_coverage(intervals, window, complete=False)
    assert coverage.missing_intervals is None
    assert coverage.gap_intervals is None


def test_pinned_tzdata_rules_are_preferred():
    rules = timestamps.load_berlin_rules()
    assert rules.zone.key == "Europe/Berlin"
    assert (rules.source, rules.version) == ("tzdata", version("tzdata"))


def test_tzdata_rules_can_load_without_package_version(monkeypatch):
    def no_version(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(timestamps, "version", no_version)
    rules = timestamps.load_berlin_rules()
    assert rules.zone.key == "Europe/Berlin"
    assert (rules.source, rules.version) == ("tzdata", "unknown")


@pytest.mark.parametrize("metadata,expected", [("# version 2026f\n", "2026f"), (None, "unknown")])
def test_system_fallback_reports_its_own_version(tmp_path, monkeypatch, metadata, expected):
    directory = tmp_path / "system"
    system_rule = directory / "Europe" / "Berlin"
    system_rule.parent.mkdir(parents=True)
    system_rule.write_bytes(files("tzdata.zoneinfo").joinpath("Europe", "Berlin").read_bytes())
    if metadata is not None:
        (directory / "tzdata.zi").write_text(metadata, encoding="utf-8")
    monkeypatch.setattr(timestamps, "files", lambda _: tmp_path / "missing")
    monkeypatch.setattr(timestamps.zoneinfo, "TZPATH", (str(directory),))
    rules = timestamps.load_berlin_rules()
    assert rules.zone.key == "Europe/Berlin"
    assert (rules.source, rules.version) == ("system", expected)


def test_unavailable_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(timestamps, "files", lambda _: tmp_path)
    monkeypatch.setattr(timestamps.zoneinfo, "TZPATH", ())
    rules = timestamps.load_berlin_rules()
    assert rules.zone is None
    assert (rules.source, rules.version) == ("unknown", "unknown")
