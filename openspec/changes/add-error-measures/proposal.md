# Proposal

## Why

Hourly electricity-demand forecasts need a consistent way to measure error before models can be compared. Explicit timestamp matching and zero-actual handling make the scores reproducible and prevent mispaired or dropped observations from distorting comparisons.

## What Changes

- Evaluate the hourly grid-load predictions of one model and one forecast origin per call, pairing actuals and forecasts by UTC target interval start.
- Provide reusable Bias, MAE, RMSE, and MAPE functions. Exclude zero-actual pairs from MAPE only; include them in Bias, MAE, and RMSE. Report how many pairs MAPE includes and excludes, and return no MAPE value when all actuals are zero.
- Reject invalid inputs without dropping observations or returning partial scores. Hourly evaluation rejects negative actual values without modifying or deleting the original ingestion data and accepts finite negative forecasts.
- Document worked synthetic examples and verify the metric, validation, and alignment rules with pytest, including both DST transitions.
- Keep hourly target preparation and backtesting outside this change. Backtesting will select comparable periods and enforce the 24-hour forecast horizon.

## Capabilities

### New Capabilities

- `error-measures`: Validate and align hourly actuals and forecasts, and calculate reproducible error measures.

### Modified Capabilities

None.

## Impact

The planned Python API belongs under `forecasting/evaluation/`, with synthetic tests under `tests/` and methods documentation under `docs/`. It uses the existing dependencies and leaves the SMARD ingestion contract, CLI, and raw data unchanged.
