"""Opt-in regression test for the original local SMARD snapshot."""

import os
from hashlib import sha256
from pathlib import Path

import pandas as pd
import pytest

from smard import ingest_smard

SNAPSHOT = (Path(__file__).resolve().parents[1] / "data" / "raw"
            / "Actual_consumption_202101010000_202612010000_Quarterhour.csv")
SNAPSHOT_SHA256 = "829eafa9039d7d3a2bee84f7b351459a87818f9d90e11971d01ee6c548ee4411"
START = "2020-12-31T23:00:00Z"
END = "2026-11-30T23:00:00Z"


@pytest.mark.skipif(os.environ.get("SMARD_FULL_SNAPSHOT") != "1", reason="set SMARD_FULL_SNAPSHOT=1 to opt in")
def test_full_snapshot():
    assert SNAPSHOT.is_file(), f"Original snapshot required at {SNAPSHOT}"
    assert sha256(SNAPSHOT.read_bytes()).hexdigest() == SNAPSHOT_SHA256

    result = ingest_smard(SNAPSHOT, START, END)
    report, frame = result.report, result.frame
    assert not report.has_errors, report.to_json()
    assert frame is not None
    assert report.sha256 == sha256(SNAPSHOT.read_bytes()).hexdigest() == SNAPSHOT_SHA256
    assert len(frame) == report.row_count == report.expected.interval_count == report.resolved_interval_count == 207_360
    assert report.missing_interval_count == report.gap_interval_count == report.duplicate_start_count == 0
    assert not report.skipped_checks
    assert frame["start_utc"].is_unique
    assert frame["start_utc"].diff().iloc[1:].eq(pd.Timedelta(minutes=15)).all()
    assert frame["start_utc"].iloc[0] == pd.Timestamp(START)
    assert frame["end_utc"].iloc[-1] == pd.Timestamp(END)
    assert report.dst_end_difference_count == 12
    assert report.issues["dst_end_label_difference"].count == 12
    residual = "Residual load [MWh] Original resolutions"
    assert report.column_quality[residual].missing_count == frame[residual].isna().sum() == 3
