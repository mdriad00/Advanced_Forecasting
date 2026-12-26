"""Validate a local SMARD actual-consumption export and print its JSON report."""

import argparse
from collections.abc import Sequence
from pathlib import Path

from smard import ingest_smard


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Path to the raw SMARD CSV")
    parser.add_argument("--expected-start-utc", required=True, help="Inclusive ISO 8601 UTC start (use Z)")
    parser.add_argument("--expected-end-utc", required=True, help="Exclusive ISO 8601 UTC end (use Z)")
    args = parser.parse_args(argv)

    result = ingest_smard(args.csv, args.expected_start_utc, args.expected_end_utc)
    print(result.report.to_json())
    return int(result.report.has_errors)


if __name__ == "__main__":
    raise SystemExit(main())
