# Electricity Consumption Forecasting in Germany

## Project Overview 

This project is developed as part of the Advanced Analytics course in the winter semester 2026/27.

The objective is to analyze historical electricity consumption in Germany and develop forecasting models to predict future electricity demand. Different forecasting approaches will be evaluated and compared to identify their strengths and limitations.

## Dataset

- **Source:** SMARD Electricity Market Data
- **Country:** Germany
- **Variable:** Actual electricity consumption
- **Period:** January 2021 – November 2026
- **Original resolution:** 15 minutes
- **Format:** CSV
- **Website:** https://www.smard.de/

## Project Objectives

- Analyze historical electricity consumption patterns.
- Identify trends and seasonal behavior.
- Develop baseline and advanced forecasting models.
- Compare forecasting accuracy using appropriate evaluation metrics.
- Ensure reproducibility through documented workflows and automated testing.

## Validate a SMARD export

Run from the repository root with the existing `.venv` and the pins in `requirements.txt`.
Pass the path to one local English-language SMARD actual-consumption quarter-hour CSV
and explicitly declare the expected, quarter-hour-aligned UTC coverage. The start is
inclusive and the end is exclusive. For the project snapshot, use:

```bash
./.venv/bin/python main.py \
  data/raw/Actual_consumption_202101010000_202612010000_Quarterhour.csv \
  --expected-start-utc 2020-12-31T23:00:00Z \
  --expected-end-utc 2026-11-30T23:00:00Z \
  > smard-validation-report.json
```

Redirect stdout to a **separate** file: the shell truncates the redirection target
before it runs Python. The command emits JSON and exits `0` for a valid file,
including when there are warnings, or `1` for blocking validation errors.
The report includes the input SHA-256, parser and runtime versions, timezone rule
provenance, coverage, quality counts, and up to five source examples per issue.
Record numbers are one-based and exclude the header. A skipped check could not be
completed; where some records could be checked, the report may include partial counts.

The Python API is `smard.ingest_smard(path, expected_start_utc, expected_end_utc)`.
Its result contains `report` and, if there are no blocking errors, `frame`. The
frame preserves the original timestamp strings and exposes UTC starts and ends.
Numeric observations are exact `Decimal` MWh values; the residual-load `-` is
represented as `None`. Partial repeated autumn hours are rejected because the
available labels cannot establish their UTC offsets without guessing.

Run the default synthetic test suite with:

```bash
./.venv/bin/python -m pytest
```

With the original snapshot at the path above, opt in to the full-snapshot test:

```bash
SMARD_FULL_SNAPSHOT=1 ./.venv/bin/python -m pytest tests/test_smard_snapshot.py
```

The test verifies the checksum and the snapshot's expected coverage and counts.
See [the data README](data/README.md) for snapshot provenance, checksum, and attribution.

## Development Methodology

The project follows Spec-Driven Development (SDD) supported by AI-assisted coding.

The development workflow uses:

- Git and GitHub for version control.
- OpenCode for agentic coding.
- OpenSpec for specification management.
- pytest for automated testing.
- PyCharm as the development environment.

## Technology Stack

- Python 3.15.2
- pandas
- NumPy
- Matplotlib
- SciPy
- statsmodels
- scikit-learn
- pytest

## Environment Setup

Create a Python virtual environment:

```bash
python3 -m venv .venv
```

Activate the virtual environment on macOS or Linux:

```bash
source .venv/bin/activate
```

Install the required dependencies:

```bash
python -m pip install -r requirements.txt
```

Verify the installed dependencies:

```bash
python -m pip check
```

## Project Status

Project setup and SMARD quarter-hour data ingestion and validation are complete. Forecasting specification and implementation work is ongoing.

- [x] Git repository initialized
- [x] Python virtual environment configured
- [x] OpenSpec initialized
- [x] Python dependencies installed
- [x] Dependency and import checks completed
- [x] Agent configuration and OpenSpec workflow
- [x] Dataset integration and validation (207,360 quarter-hour intervals; no blocking errors, UTC gaps or duplicate starts)
- [x] SMARD ingestion specification
- [x] Automated ingestion and validation tests
- [ ] Error measures specification ([PR #3](https://github.com/mdriad00/Advanced_Forecasting/pull/3), in review; implementation and tests pending)
- [ ] Remaining project specifications
- [ ] Exploratory data analysis
- [ ] Hourly target preparation and preprocessing
- [ ] Forecasting model implementation
- [ ] Model evaluation and backtesting
- [ ] Automated testing for the remaining capabilities
- [ ] Final documentation

## Reproducibility

Project dependencies are recorded in `requirements.txt`. Data preprocessing decisions, model configurations, evaluation procedures, and development decisions will be documented throughout the project.
