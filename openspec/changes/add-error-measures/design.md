# Design

## Context

`smard.ingest_smard` exposes quarter-hour `start_utc` and `end_utc` values and stores primary grid-load observations as `Decimal` MWh. The ingestion contract preserves zero and negative grid-load observations and flags them with warnings. See [the proposal](proposal.md) for the motivation and [the error-measures delta](specs/error-measures/spec.md) for the behavior contract.

## Goals / Non-Goals

**Goals**

- Provide one in-memory hourly evaluation entry point and reusable numeric functions that accept pairs without timestamp metadata.
- Validate the entire scoring input before computing scores. Make timestamp failures and the MAPE denominator auditable.

**Non-goals**

- Decide how to aggregate quarter-hour readings, choose the hourly target unit, repair invalid data, or infer a timezone from local labels.
- Generate forecasts, verify model training cutoffs, enforce the forecast horizon, or write evaluation reports.

## Decisions

1. **Keep the hourly evaluator separate from the numeric functions.** Accept two pandas Series with timezone-aware `DatetimeIndex` indexes keyed by target interval start. The caller supplies one model's forecasts from one origin, preselected actuals for the same span, and a consistent target and unit. No model or origin columns are required. The evaluator owns alignment and calls reusable Bias, MAE, RMSE, and MAPE functions on paired values. Return a structured in-memory result with `bias`, `mae`, `rmse`, `mape`, `mape_included_count`, and `mape_excluded_count`. This gives backtesting one result to consume while keeping metric calculations independent of pandas indexes and forecast metadata.
2. **Compare UTC keys before pairing values.** Check for a timezone-aware index and missing timestamps, convert to UTC, and check duplicates and exact key equality. Then order both inputs by those keys and check for whole UTC hours and one-hour elapsed steps. Operate on derived data so caller inputs stay unchanged. Positional pairing can mismatch equal-length inputs; an inner join would lose unmatched observations. Checking UTC cadence accepts both DST transitions without relying on local wall-clock continuity.
3. **Validate scoring values at the evaluation boundary.** Validate both sides before calculation and report failures as `ValueError` with the input side and target timestamp where available. Report missing and unexpected UTC starts for a mismatch, and identify the gap or duplicate for a cadence or uniqueness failure. Reject missing values, numeric strings and other nonnumeric values, nonfinite values, and negative hourly actuals. Accept `Decimal` actuals and real numeric forecasts, including finite negative floats. A negative source observation remains present in ingestion with its warning; a negative hourly input fails evaluation without clipping or dropping the row.
4. **Give MAPE an explicit denominator.** Calculate the signed, absolute, and squared errors over all pairs. Standalone MAPE rejects negative actuals before filtering pairs, so a negative actual never contributes to the zero-exclusion count. Standalone Bias, MAE, and RMSE continue to score valid numeric pairs with signed actuals. For MAPE, count positive actuals as included and exclude exactly zero actuals after validation. Return `None` when all valid actuals are zero, including when both actual and forecast are zero throughout. Compute the percentage directly with existing dependencies: an epsilon substitute would assign a score to zero-actual pairs, and adding an epsilon or cutoff for small positives would change which observations count.
5. **Leave period selection and leakage checks to backtesting.** The evaluator validates the supplied span only. Backtesting will select the expected start and end, enforce the 24-hour horizon, and use the same forecast origins and target hours across models. It must assemble forecasts using information available at the origin and use held-out actuals for scoring. The evaluator has no model or training metadata with which to verify that separation.
6. **Fail on numeric range errors before returning a result.** Apply these checks in both the hourly evaluator and the reusable metric functions. Validate sign where required and distinguish exact zeros before float conversion. Reject a nonzero input if conversion yields either signed float zero; also reject conversion overflow and any conversion yielding `NaN` or infinity. For example, `Decimal("1e-1000")` is positive and must not become a MAPE exclusion, and `Decimal("1e1000")` is finite as a decimal but outside the float range. Reject nonfinite intermediate results as they occur and nonfinite final scores before returning. Use float scores without display rounding and return neither partial scores nor MAPE counts when any validation or calculation step fails.

## Risks / Trade-offs

- **MAPE can be dominated by a small positive actual.** Keep it eligible and report MAPE alongside the absolute-scale scores and counts.
- **Identical supplied indexes can both omit an endpoint.** Reject shared internal gaps locally; backtesting must verify the span against the expected target window to detect endpoint omissions.
- **Mixed `Decimal` and float inputs are scored at floating-point precision.** Retain exact source values in ingestion, compare test scores with an explicit tolerance, and surface numeric range failures instead of returning misleading scores.
- **UTC equality cannot verify units or target semantics.** Hourly preparation must provide the same target convention and unit for actuals and forecasts. The examples below use MWh per hourly interval.

## Worked synthetic examples

For starts `2021-01-01T00:00Z`, `01:00Z`, and `02:00Z` on the same date, actuals `[100, 200, 0]` MWh and forecasts `[110, 160, 5]` MWh give errors `[10, -40, 5]` MWh:

- Bias: `(10 - 40 + 5) / 3 = -25/3` MWh.
- MAE: `(10 + 40 + 5) / 3 = 55/3` MWh.
- RMSE: `sqrt((100 + 1600 + 25) / 3) = sqrt(575)` MWh.
- MAPE: `100 × (10/100 + 40/200) / 2 = 15%`, with two included pairs and one excluded pair.

For the first two of those hours, actuals `[0, 0]` MWh and forecasts `[0, 4]` MWh give errors `[0, 4]` MWh. Bias and MAE are `(0 + 4) / 2 = 2` MWh, RMSE is `sqrt((0 + 16) / 2) = sqrt(8)` MWh, and MAPE is `None` with zero included pairs and two excluded pairs.

Use these independently derived expectations in pytest. For alignment tests, use distinct actual values and a shuffled forecast so incorrect positional pairing changes the scores. For DST, use explicit UTC counterparts of both repeated autumn hours and consecutive elapsed hours through the spring transition.
