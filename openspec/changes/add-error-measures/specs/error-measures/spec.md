# Error Measures Spec Delta

## Purpose

Score hourly electricity-demand forecasts against matching actuals with reproducible error measures and explicit input validation.

## ADDED Requirements

### Requirement: Evaluate one model and forecast origin per call

The evaluator SHALL score supplied hourly grid-load actuals and forecasts for one model and one forecast origin per call. Callers SHALL supply the same target and unit on both sides. The evaluator SHALL accept any nonempty contiguous hourly span and SHALL leave the expected start, end, and 24-hour horizon to backtesting.

#### Scenario: Score spans shorter than the backtesting horizon
- **WHEN** a caller supplies one valid hourly pair or three consecutive valid hourly pairs from one model and forecast origin
- **THEN** the evaluator SHALL score the supplied span without requiring 24 pairs.

### Requirement: Align by timezone-aware target starts

The evaluator SHALL require timezone-aware target interval start timestamps on both inputs, normalize them to UTC, and pair by exact UTC instant in chronological order. It SHALL reject missing or duplicate timestamps and differing timestamp sets without discarding observations or modifying either input.

#### Scenario: Match the same instants with different zones and row order
- **WHEN** actuals use UTC and forecasts use Europe/Berlin timestamps for the same instants in a different order
- **THEN** each forecast SHALL be paired with the actual at its UTC instant and neither input SHALL change.

#### Scenario: Reject equal-length shifted timestamps
- **WHEN** equal-length inputs contain different target UTC starts
- **THEN** the evaluator SHALL report the mismatch and return no scores.

#### Scenario: Reject duplicate target starts
- **WHEN** either input contains two timestamps representing the same UTC instant
- **THEN** the evaluator SHALL report the duplicate and return no scores.

#### Scenario: Reject missing and timezone-naive timestamps
- **WHEN** either input has a missing or timezone-naive target timestamp
- **THEN** the evaluator SHALL report the invalid timestamp and return no scores.

#### Scenario: Keep both autumn occurrences of the same local hour
- **WHEN** the two Europe/Berlin `02:00` starts at autumn rollback carry offsets `+02:00` and `+01:00`
- **THEN** the evaluator SHALL score both hours separately against their distinct UTC counterparts.

#### Scenario: Preserve elapsed-hour continuity during spring advance
- **WHEN** the Europe/Berlin `01:00` and `03:00` starts at spring advance represent consecutive UTC hours
- **THEN** the evaluator SHALL score both hours without reporting a gap.

### Requirement: Validate hourly UTC cadence

The evaluator SHALL require whole-hour UTC starts with one hour of elapsed time between successive targets in the supplied span. It SHALL reject off-hour starts and internal gaps without rounding timestamps or filling missing hours.

#### Scenario: Reject off-hour starts
- **WHEN** both series include a matching timestamp that is not on a whole UTC hour
- **THEN** the evaluator SHALL report the off-hour timestamp and return no scores.

#### Scenario: Reject a shared internal gap
- **WHEN** both series omit the same hour between their first and last target starts
- **THEN** the evaluator SHALL report the gap and return no scores.

### Requirement: Validate values without dropping invalid observations

The evaluator SHALL accept decimal actuals and floating-point forecasts, reject empty inputs and any missing, nonnumeric, or nonfinite value, and reject negative actual grid load. It SHALL accept finite negative forecasts. Failures SHALL identify the offending input and target timestamp when available and SHALL return no partial scores or drop, replace, or impute observations.

#### Scenario: Accept decimal actuals and floating-point forecasts
- **WHEN** valid nonnegative decimal actuals are paired with finite floating-point forecasts
- **THEN** the evaluator SHALL score those pairs.

#### Scenario: Reject an empty input
- **WHEN** either input contains no observations
- **THEN** the evaluator SHALL report an empty input and return no scores.

#### Scenario: Reject missing, nonnumeric, and nonfinite values
- **WHEN** either series contains a missing, nonnumeric, or nonfinite value, including a missing forecast paired with a zero actual
- **THEN** the evaluator SHALL report the invalid value and return no scores.

#### Scenario: Reject negative hourly actuals
- **WHEN** an hourly actual is negative, even though ingestion preserves negative source readings with a warning
- **THEN** the evaluator SHALL reject the supplied hourly actual and SHALL neither change ingestion behavior nor remove the observation to produce scores.

#### Scenario: Score negative forecasts
- **WHEN** a valid actual of `100` MWh is paired with a finite forecast of `-20` MWh
- **THEN** the evaluator SHALL report Bias of `-120` MWh, MAE and RMSE of `120` MWh, and MAPE of `120%`.

### Requirement: Accept only valid real numeric values

The hourly evaluator and each reusable metric function SHALL accept only finite real numeric values that satisfy the applicable value validation rules. They SHALL reject Boolean and complex values in both actual and forecast inputs without coercing them to real numbers or returning a score.

#### Scenario: Reject Boolean actuals and forecasts
- **WHEN** `True` or `False` appears as an actual or forecast supplied to the hourly evaluator or any reusable metric function
- **THEN** the operation SHALL reject the Boolean value and return no score.

#### Scenario: Reject complex actuals and forecasts
- **WHEN** a complex value appears as an actual or forecast supplied to the hourly evaluator or any reusable metric function, including a value with a zero imaginary part
- **THEN** the operation SHALL reject the complex value and return no score.

### Requirement: Require nonempty equal-length inputs for reusable metrics

Each reusable metric function SHALL require actual and forecast inputs of the same nonzero length. It SHALL reject empty or unequal-length inputs without truncating, padding, or returning a score.

#### Scenario: Reject empty paired inputs
- **WHEN** a reusable metric function receives no actual values and no forecast values
- **THEN** it SHALL report empty inputs and return no metric result.

#### Scenario: Reject unequal-length paired inputs
- **WHEN** a reusable metric function receives different numbers of actual and forecast values, including when only one input is empty
- **THEN** it SHALL reject the inputs and return no metric result without truncating or padding either input.

### Requirement: Reject numeric range failures on float conversion

The hourly evaluator and each reusable metric function SHALL reject any nonzero value that converts to either signed float zero, any value that converts to NaN or infinity, and any float conversion that overflows. A conversion failure SHALL return no scores or MAPE counts.

#### Scenario: Reject conversion underflow to float zero
- **WHEN** an actual or forecast contains a finite nonzero value such as the decimal `1e-1000` that converts to float zero
- **THEN** the operation SHALL report a numeric range failure without treating the value as zero or returning scores or MAPE counts.

#### Scenario: Reject conversion overflow or a nonfinite float
- **WHEN** conversion of an actual or forecast overflows, as with a decimal such as `1e1000` outside the float range, or yields NaN or infinity
- **THEN** the operation SHALL report a numeric range failure and return no scores or MAPE counts.

### Requirement: Reject nonfinite calculations and scores

The hourly evaluator and each reusable metric function SHALL reject nonfinite intermediate calculations and nonfinite final scores. A validation or calculation failure SHALL return no partial scores or MAPE counts.

#### Scenario: Reject nonfinite calculation results
- **WHEN** otherwise valid inputs produce NaN or infinity in an intermediate calculation or a final score
- **THEN** the operation SHALL report a calculation failure and return no scores or MAPE counts, even if another score or count was already computed.

### Requirement: Compute signed bias and absolute-scale errors

Reusable metric functions SHALL accept paired numeric values without timestamps. The evaluator SHALL use them to report Bias as mean signed error, MAE as mean absolute error, and RMSE as the square root of mean squared error. Error SHALL be forecast minus actual. These measures SHALL use every valid pair, including zero actuals, and SHALL retain the input unit.

#### Scenario: Score a three-hour worked example
- **WHEN** three consecutive hourly actuals `[100, 200, 0]` MWh are paired with forecasts `[110, 160, 5]` MWh
- **THEN** Bias SHALL be `-25/3` MWh, MAE SHALL be `55/3` MWh, and RMSE SHALL be `sqrt(575)` MWh, within floating-point tolerance.

#### Scenario: Interpret bias sign and cancellation
- **WHEN** a forecast is above or below the actual, or equal-magnitude positive and negative errors cancel across pairs
- **THEN** Bias SHALL be positive for the first case, negative for the second, and zero for cancellation, with MAE and RMSE still positive in the cancellation case.

#### Scenario: Score perfect forecasts
- **WHEN** forecasts exactly match all actuals and at least one actual is positive
- **THEN** Bias, MAE, RMSE, and MAPE SHALL all be zero.

#### Scenario: Calculate metrics directly on paired values
- **WHEN** the metric functions receive the same valid pairs without timestamps
- **THEN** their scores and MAPE counts SHALL agree with those returned by the hourly evaluator.

### Requirement: Exclude zero actuals only from MAPE

MAPE SHALL be 100 times the mean of absolute error divided by actual over pairs with positive actuals. The result SHALL report the counts of included pairs and pairs excluded because their actual is zero. When all actuals are zero, MAPE SHALL be `None` and the other measures SHALL still score all pairs.

#### Scenario: Mixed zero and positive actuals
- **WHEN** actuals `[100, 200, 0]` MWh are paired with forecasts `[110, 160, 5]` MWh
- **THEN** MAPE SHALL be `15%`, with two included pairs and one excluded pair.

#### Scenario: All actuals are zero
- **WHEN** actuals `[0, 0]` MWh are paired with forecasts `[0, 4]` MWh
- **THEN** MAPE SHALL be `None`, with zero included pairs and two excluded pairs, while Bias and MAE SHALL be `2` MWh and RMSE SHALL be `sqrt(8)` MWh, within floating-point tolerance.

#### Scenario: Small positive actuals remain eligible
- **WHEN** a small positive actual of `0.0001` MWh is paired with a forecast of `0.0002` MWh
- **THEN** MAPE SHALL be `100%` within floating-point tolerance, with one included pair and zero excluded pairs.

### Requirement: Reject negative actuals in standalone MAPE

Standalone MAPE SHALL reject any negative actual before selecting eligible pairs and SHALL return no MAPE score or counts on failure. Only zero actuals SHALL count as exclusions and positive actuals SHALL remain eligible. The MAPE sign rule SHALL NOT restrict otherwise valid signed numeric pairs passed to standalone Bias, MAE, or RMSE.

#### Scenario: Reject negative actuals in standalone MAPE
- **WHEN** standalone MAPE receives a negative actual, even if other pairs have zero or positive actuals
- **THEN** it SHALL reject the input without returning a score or counts and SHALL NOT classify the negative actual as a zero exclusion
- **AND** standalone Bias, MAE, and RMSE SHALL score the same otherwise valid pairs.
