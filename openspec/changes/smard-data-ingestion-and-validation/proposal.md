# Proposal

## Why

The project needs a reproducible way to ingest SMARD actual electricity consumption before forecasting. A naïve timestamp parser would confuse daylight-saving transitions with gaps or duplicates and could misinterpret exported interval ends or missing values.

## What Changes

- Add read-only CSV ingestion that enforces the inspected schema, accepts explicitly declared coverage, and preserves source labels and row order. Keep `grid load [MWh] Original resolutions` as the primary target in MWh.
- Resolve German local starts to unique UTC instants, derive 15-minute elapsed interval ends, and validate coverage and data quality. Return a deterministic JSON report and expose a validated DataFrame only if no blocking errors are present.
- Provide a reproducible `main.py` entry point, synthetic pytest coverage, an optional full-snapshot test, and documentation for usage, provenance, and licensing.
- Exclude exploratory data analysis, aggregation, imputation, feature engineering, forecasting, and model evaluation.

## Capabilities

### New Capabilities

- `smard-data-ingestion`: Read, normalize, and validate SMARD actual-consumption CSVs with traceable diagnostics and provenance.

### Modified Capabilities

None.

## Impact

Adds a top-level `smard/` package, replaces the starter stub in `main.py`, and adds tests and documentation, including `data/README.md`. Uses the existing Python environment and dependencies. Raw data stays unchanged; any redistribution must preserve the applicable CC BY 4.0 attribution and license notices.
