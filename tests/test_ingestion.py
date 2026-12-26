import json
import platform
import subprocess
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import pytest

from smard import ingest_smard, timestamps
from smard.ingestion import _read_csv

HEADER = (
    "Start date;End date;grid load [MWh] Original resolutions;"
    "Grid load incl. hydro pumped storage [MWh] Original resolutions;"
    "Hydro pumped storage [MWh] Original resolutions;Residual load [MWh] Original resolutions"
)
ROW = "Jan 1, 2021 12:00 AM;Jan 1, 2021 12:15 AM;11,243.25;11243.25;0.00;-"


@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"])
def test_utf8_csv_midnight_noon_and_mwh(tmp_path, bom):
    path = tmp_path / "input.csv"
    noon = ROW.replace("AM", "PM").replace(";-", ";-45.05")
    path.write_bytes(bom + f"{HEADER}\r\n{ROW}\r\n{noon}\r\n".encode())
    parsed = _read_csv(path)

    assert not parsed.problems
    midnight, midday = parsed.records
    assert midnight.local_start == datetime(2021, 1, 1)
    assert midnight.local_end == datetime(2021, 1, 1, 0, 15)
    assert midday.local_start == datetime(2021, 1, 1, 12)
    assert midday.local_end == datetime(2021, 1, 1, 12, 15)
    assert midnight.hundredths == (1124325, 1124325, 0, None)
    assert midday.hundredths[-1] == -4505


@pytest.mark.parametrize("parts", [
    [1, 0, 2, 3, 4, 5], [0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 4], [0, 1, 2, 3, 4, 5, 5],
])
def test_header_must_match_exact_order(tmp_path, parts):
    path = tmp_path / "input.csv"
    headings = HEADER.split(";")
    path.write_text(";".join(headings[i] for i in parts) + "\n" + ROW, encoding="utf-8")
    assert [p.code for p in _read_csv(path).problems] == ["invalid_header"]


@pytest.mark.parametrize(("payload", "code"), [
    (None, "unreadable_input"),
    (b"", "no_data_rows"),
    (HEADER.encode(), "no_data_rows"),
    (HEADER.replace("grid load [", "Grid load [").encode(), "invalid_header"),
    (b"\xff", "invalid_encoding"),
    (b'"unclosed', "invalid_csv"),
    (f'{HEADER}\n"unclosed'.encode(), "invalid_csv"),
    (f"{HEADER}\n{ROW[:-2]}".encode(), "wrong_record_width"),
    (f"{HEADER}\n{ROW};extra".encode(), "wrong_record_width"),
    (f"{HEADER}\n\n".encode(), "wrong_record_width"),
])
def test_structural_errors(tmp_path, payload, code):
    path = tmp_path / "input.csv"
    if payload is not None:
        path.write_bytes(payload)
    parsed = _read_csv(path)
    assert [p.code for p in parsed.problems] == [code]
    assert parsed.sha256 == (None if payload is None else sha256(payload).hexdigest())
    if payload is not None:
        assert path.read_bytes() == payload


@pytest.mark.parametrize(("index", "value", "code"), [
    (0, "Feb 29, 2021 12:00 AM", "invalid_timestamp"),
    (1, "Jan 1, 2021 0:15 AM", "invalid_timestamp"),
    (0, "Dez 1, 2021 12:00 AM", "invalid_timestamp"),
    (0, "", "invalid_timestamp"),
    (2, "11,24.25", "invalid_numeric"),
    (2, "1,2345.25", "invalid_numeric"),
    (2, "11.243,25", "invalid_numeric"),
    (2, "11243.2", "invalid_numeric"),
    (2, "11243", "invalid_numeric"),
    (2, "NaN", "invalid_numeric"),
    (2, "inf", "invalid_numeric"),
    (2, "-", "invalid_numeric"),
    (3, "-", "invalid_numeric"),
    (4, "-", "invalid_numeric"),
    (5, " -", "invalid_numeric"),
    (5, "", "invalid_numeric"),
])
def test_field_errors_are_column_specific(tmp_path, index, value, code):
    path = tmp_path / "input.csv"
    fields = ROW.split(";")
    fields[index] = value
    path.write_text(f"{HEADER}\n" + ";".join(fields), encoding="utf-8")
    problem, = _read_csv(path).problems
    assert (problem.code, problem.record_number, problem.column, problem.value) == (
        code, 1, HEADER.split(";")[index], value,
    )


@pytest.mark.parametrize("bad_record", [False, True])
def test_source_record_traceability_and_hash(tmp_path, bad_record):
    path = tmp_path / "input.csv"
    # A quoted multiline record counts as one data record, not two lines.
    middle = '\r\n"wrong\r\nwidth"' if bad_record else ""
    noon = ROW.replace("AM", "PM")
    payload = f"\ufeff{HEADER}\r\n{noon}{middle}\r\n{ROW}\r\n".encode()
    path.write_bytes(payload)
    parsed = _read_csv(path)

    assert bool(parsed.problems) == bad_record
    assert parsed.row_count == 2 + bad_record
    assert [r.number for r in parsed.records] == [1, 2 + bad_record]
    assert [(r.start_label, r.end_label) for r in parsed.records] == [
        ("Jan 1, 2021 12:00 PM", "Jan 1, 2021 12:15 PM"),
        ("Jan 1, 2021 12:00 AM", "Jan 1, 2021 12:15 AM"),
    ]
    assert [r.hundredths[0] for r in parsed.records] == [1124325, 1124325]
    assert parsed.sha256 == sha256(payload).hexdigest()
    assert path.read_bytes() == payload


START = "2020-12-31T23:00:00Z"


def write_rows(path, minutes, values=None):
    local = datetime(2021, 1, 1)

    def label(offset):
        value = local + timedelta(minutes=offset)
        return f"Jan 1, 2021 {value.hour % 12 or 12}:{value.minute:02} AM"

    if values is None:
        values = [("11,243.25", "11243.25", "0.00", "-45.05")] * len(minutes)
    rows = (";".join((label(minute), label(minute + 15), *mwh)) for minute, mwh in zip(minutes, values))
    payload = (HEADER + "\n" + "\n".join(rows) + "\n").encode()
    path.write_bytes(payload)
    return payload


def test_warnings_respect_exact_tolerance_and_preserve_mwh(tmp_path):
    path = tmp_path / "input.csv"
    payload = write_rows(path, [0, 15, 30, 45], [
        ("0.00", "0.01", "0.00", "-"),
        ("-1.00", "-1.01", "0.00", "-2.00"),
        ("100.10", "101.12", "1.00", "0.00"),
        ("100.10", "101.08", "1.00", "1.00"),
    ])
    result = ingest_smard(path, START, "2021-01-01T00:00Z")
    report, frame = result.report, result.frame

    assert not report.has_errors
    assert {code: issue.count for code, issue in report.issues.items()} == {
        "residual_load_missing": 1, "zero_grid_load": 1, "negative_grid_load": 1,
        "component_discrepancy": 2,
    }
    assert [example.record_number for example in report.issues["component_discrepancy"].examples] == [3, 4]
    assert all(issue.severity == "warning" for issue in report.issues.values())
    primary, _, pumping, residual = HEADER.split(";")[2:]
    assert report.column_quality[primary].zero_count == report.column_quality[primary].negative_count == 1
    assert report.column_quality[pumping].zero_count == 2
    assert report.column_quality[residual].missing_count == report.column_quality[residual].negative_count == 1
    assert report.column_quality[residual].valid_count == 3
    assert report.component_rows_checked == 4
    assert frame["source_record_number"].tolist() == [1, 2, 3, 4]
    assert frame["Start date"].tolist() == [f"Jan 1, 2021 12:{m:02} AM" for m in (0, 15, 30, 45)]
    assert frame["End date"].iloc[-1] == "Jan 1, 2021 1:00 AM"
    assert str(frame["start_utc"].dtype) == str(frame["end_utc"].dtype) == "datetime64[us, UTC]"
    assert frame[primary].tolist() == list(map(Decimal, ("0.00", "-1.00", "100.10", "100.10")))
    assert frame[pumping].iloc[0].as_tuple() == Decimal("0.00").as_tuple()
    assert frame[residual].tolist() == [None, Decimal("-2.00"), Decimal("0.00"), Decimal("1.00")]
    assert report.sha256 == sha256(payload).hexdigest()
    assert path.read_bytes() == payload


@pytest.mark.parametrize("minutes,end,code", [
    ([0, 30], "2020-12-31T23:45Z", "utc_gap"),
    ([0, 15, 15], "2020-12-31T23:30Z", "duplicate_utc_start"),
    ([0, 30, 15], "2020-12-31T23:45Z", "out_of_order_utc_start"),
    ([0, 12], "2020-12-31T23:30Z", "off_grid_utc_start"),
    ([0, 15], "2020-12-31T23:15Z", "utc_start_outside_window"),
    ([0, 15], "2020-12-31T23:45Z", "coverage_mismatch"),
    ([0], "2021-01-01T00:00+01:00", "invalid_coverage_bounds"),
])
def test_blocking_timeline_errors_withhold_frame(tmp_path, minutes, end, code):
    path = tmp_path / "input.csv"
    payload = write_rows(path, minutes)
    result = ingest_smard(path, START, end)
    assert result.frame is None
    assert result.report.issues[code].severity == "error"
    assert result.report.sha256 == sha256(payload).hexdigest()
    assert path.read_bytes() == payload


@pytest.mark.parametrize("start_ns,end_ns", [(0, 0), (1, 0), (0, 1)])
def test_pandas_utc_bounds_must_align_at_nanosecond_precision(tmp_path, start_ns, end_ns):
    path = tmp_path / "input.csv"
    write_rows(path, [0])
    start = pd.Timestamp(START) + pd.Timedelta(nanoseconds=start_ns)
    end = pd.Timestamp("2020-12-31T23:15Z") + pd.Timedelta(nanoseconds=end_ns)

    result = ingest_smard(path, start, end)
    report = json.loads(result.report.to_json())
    if start_ns or end_ns:
        assert result.frame is None
        assert report["expected"]["interval_count"] is None
        assert report["issues"] == [
            {"code": "invalid_coverage_bounds", "severity": "error", "count": 1, "examples": []},
        ]
        assert "utc_coverage" in report["skipped_checks"]
    else:
        assert result.frame is not None
        assert report["expected"]["interval_count"] == 1
        assert not report["issues"]


@pytest.mark.parametrize("start_label,end_label,code,resolved", [
    ("2:15 AM", "2:30 AM", "nonexistent_start", 0),
    ("1:45 AM", "3:00 AM", "end_label_mismatch", 1),
])
def test_invalid_spring_dst_labels_are_blocking(tmp_path, start_label, end_label, code, resolved):
    path = tmp_path / "spring.csv"
    path.write_text(f"{HEADER}\nMar 28, 2021 {start_label};Mar 28, 2021 {end_label};10.00;10.00;0.00;9.00\n",
                    encoding="utf-8")

    result = ingest_smard(path, "2021-03-28T00:45Z", "2021-03-28T01:00Z")
    report = json.loads(result.report.to_json())
    assert result.frame is None
    assert [(i["code"], i["severity"], i["count"]) for i in report["issues"]] == [(code, "error", 1)]
    assert report["issues"][0]["examples"][0]["record_number"] == 1
    assert report["resolved_interval_count"] == resolved
    assert ("utc_coverage" in report["skipped_checks"]) == (resolved == 0)
    assert "dst_end_label_comparison" in report["skipped_checks"]


def test_incomplete_repeated_autumn_hour_is_blocking(tmp_path):
    path = tmp_path / "autumn.csv"
    labels = [("2:00", "2:15"), ("2:15", "2:30"), ("2:30", "2:45"), ("2:45", "3:00")]
    rows = (f"Oct 31, 2021 {start} AM;Oct 31, 2021 {end} AM;10.00;10.00;0.00;9.00\n"
            for start, end in labels + labels[:-1])
    path.write_text(HEADER + "\n" + "".join(rows), encoding="utf-8")

    result = ingest_smard(path, "2021-10-31T00:00Z", "2021-10-31T02:00Z")
    report = json.loads(result.report.to_json())
    assert result.frame is None
    issue, = report["issues"]
    assert (issue["code"], issue["severity"], issue["count"]) == ("unresolved_autumn_block", "error", 7)
    assert [example["record_number"] for example in issue["examples"]] == [1, 2, 3, 4, 5]
    assert report["resolved_interval_count"] == 0
    assert "utc_coverage" in report["skipped_checks"]
    assert "end_label_convention" not in report["skipped_checks"]


def test_unavailable_timezone_rules_are_blocking(tmp_path, monkeypatch):
    path = tmp_path / "input.csv"
    write_rows(path, [0])
    monkeypatch.setattr(timestamps, "files", lambda _: tmp_path / "missing")
    monkeypatch.setattr(timestamps.zoneinfo, "TZPATH", ())
    result = ingest_smard(path, START, "2020-12-31T23:15Z")
    assert result.frame is None
    assert result.report.issues["timezone_rules_unavailable"].severity == "error"
    report = json.loads(result.report.to_json())
    assert report["timezone"] == {"zone": "Europe/Berlin", "source": "unknown", "version": "unknown"}
    assert report["resolved_interval_count"] is None
    assert "utc_coverage" in report["skipped_checks"]
    assert "end_label_convention" not in report["skipped_checks"]


@pytest.mark.parametrize("blocking", [False, True])
def test_json_metadata_determinism_and_bounded_examples(tmp_path, blocking):
    path = tmp_path / "input-with-spaces and accents Ó.csv"
    mwh = ("10.00", "not a number" if blocking else "10.00", "0.00", "-")
    payload = write_rows(path, list(range(0, 105, 15)), [mwh] * 7)
    end = "2021-01-01T00:45:00Z"
    first = ingest_smard(path, START, end)
    second = ingest_smard(path, START, end)
    assert first.report.to_json() == second.report.to_json()
    report = json.loads(first.report.to_json())

    assert (first.frame is None) == blocking
    assert report["has_errors"] == blocking
    assert report["parser_profile"] == {"id": "smard-actual-consumption-en-quarter-hour", "version": "1"}
    assert report["runtime"] == {"python_implementation": platform.python_implementation(),
                                 "python_version": platform.python_version(), "pandas_version": pd.__version__}
    assert report["timezone"] == {"zone": "Europe/Berlin", "source": "tzdata", "version": version("tzdata")}
    assert report["sha256"] == sha256(payload).hexdigest()
    assert path.read_bytes() == payload
    assert report["expected"] == {"start_utc": START, "end_utc": end, "interval_count": 7}
    assert report["observed_start"] == START and report["observed_end"] == end
    assert report["row_count"] == report["resolved_interval_count"] == 7
    assert report["gap_interval_count"] == report["missing_interval_count"] == 0
    assert report["skipped_checks"].keys() == ({"component_consistency"} if blocking else set())
    assert report["component_rows_checked"] == (0 if blocking else 7)
    for issue in report["issues"]:
        assert issue["count"] == 7
        assert [e["record_number"] for e in issue["examples"]] == [1, 2, 3, 4, 5]
    codes = [issue["code"] for issue in report["issues"]]
    assert codes == (["invalid_numeric", "residual_load_missing"] if blocking else ["residual_load_missing"])


@pytest.mark.parametrize("filename", ["missing.csv", "invalid\x00.csv"], ids=["missing-file", "embedded-nul"])
def test_unreadable_input_json_has_null_measurements(tmp_path, filename):
    result = ingest_smard(tmp_path / filename, START, "2020-12-31T23:15Z")
    report = json.loads(result.report.to_json())
    assert result.frame is None
    for key in ("sha256", "row_count", "observed_start", "observed_end", "gap_interval_count", "duplicate_start_count"):
        assert report[key] is None
    assert report["issues"] == [{"code": "unreadable_input", "severity": "error", "count": 1, "examples": []}]
    assert {"column_quality", "utc_coverage", "utc_gaps", "end_label_convention"} <= report["skipped_checks"].keys()


@pytest.mark.parametrize("blocking", [False, True])
def test_cli_stdout_redirection_and_validation_exit_status(tmp_path, blocking):
    path = tmp_path / "input with spaces.csv"
    payload = write_rows(path, [0], [("invalid" if blocking else "0.00", "0.00", "0.00", "-")])
    report_path = tmp_path / "validation.json"
    with report_path.open("wb") as output:
        run = subprocess.run(
            [sys.executable, "main.py", str(path), "--expected-start-utc", START,
             "--expected-end-utc", "2020-12-31T23:15:00Z"],
            cwd=Path(__file__).resolve().parents[1], stdout=output, stderr=subprocess.PIPE, check=False,
        )
    assert run.returncode == int(blocking)
    assert run.stderr == b""
    report = json.loads(report_path.read_bytes())
    assert report["sha256"] == sha256(payload).hexdigest()
    assert report["has_errors"] == blocking
    issues = {i["code"]: i["severity"] for i in report["issues"]}
    assert issues["residual_load_missing"] == "warning"
    assert issues["invalid_numeric" if blocking else "zero_grid_load"] == ("error" if blocking else "warning")
    assert path.read_bytes() == payload


@pytest.mark.parametrize("missing", ["csv", "--expected-start-utc", "--expected-end-utc"])
def test_cli_rejects_missing_required_argument(missing):
    args = {
        "csv": ["input.csv"],
        "--expected-start-utc": ["--expected-start-utc", START],
        "--expected-end-utc": ["--expected-end-utc", "2020-12-31T23:15Z"],
    }
    argv = [arg for name, values in args.items() if name != missing for arg in values]
    run = subprocess.run([sys.executable, "main.py", *argv], cwd=Path(__file__).resolve().parents[1],
                         capture_output=True, text=True, check=False)

    assert run.returncode == 2
    assert run.stdout == ""
    assert f"the following arguments are required: {missing}" in run.stderr
