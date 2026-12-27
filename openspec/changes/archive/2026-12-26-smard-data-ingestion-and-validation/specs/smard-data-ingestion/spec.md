# SMARD Data Ingestion Spec Delta

## Purpose

Ingest SMARD actual-consumption CSVs into a traceable, chronologically valid dataset with reproducible quality diagnostics.

## ADDED Requirements

### Requirement: Read the approved CSV profile without modifying the source

Ingestion SHALL read the supplied file as semicolon-delimited UTF-8, accepting a BOM, require the exact ordered schema, and report unreadable input, invalid encoding or CSV structure, wrong-width records, or no data rows as blocking errors. Ingestion SHALL leave the source bytes unchanged.

#### Scenario: Exact headers in order
- **WHEN** a valid SMARD actual-consumption CSV is supplied
- **THEN** its header fields SHALL be exactly the following in order:
  1. `Start date`
  2. `End date`
  3. `grid load [MWh] Original resolutions`
  4. `Grid load incl. hydro pumped storage [MWh] Original resolutions`
  5. `Hydro pumped storage [MWh] Original resolutions`
  6. `Residual load [MWh] Original resolutions`

#### Scenario: Invalid structure
- **WHEN** a header is missing, renamed, reordered, duplicated, or supplemented, a data record does not have six fields, or no data records are present
- **THEN** the report SHALL identify a blocking structural error and no validated DataFrame SHALL be returned

### Requirement: Preserve source records and parse fields explicitly

The validated DataFrame SHALL retain input row order, one-based data record numbers excluding the header, and the original start and end label strings. Date labels SHALL parse as English month abbreviations with a 12-hour clock and AM/PM. Numeric fields SHALL retain MWh and use a decimal point, two fractional digits, and correctly positioned comma thousands separators where present.

#### Scenario: Parse exported labels and values
- **WHEN** a row contains `Jan 1, 2021 12:00 AM`, `Jan 1, 2021 12:15 AM`, and grid load `11,243.25`
- **THEN** ingestion SHALL preserve both strings, resolve the start as local midnight, and produce `11243.25` MWh under the original primary-target column name

#### Scenario: Reject malformed or required missing fields
- **WHEN** a required timestamp or numeric field is blank, a date is impossible, or a numeric token has malformed grouping, the wrong decimal format, or is non-finite
- **THEN** the report SHALL identify a blocking field error; only the exact residual-load token `-` SHALL be accepted as missing

### Requirement: Normalize interval starts and distinguish exported end labels

Ingestion SHALL resolve starts in `Europe/Berlin` using source order and expose UTC starts and ends. It SHALL derive the UTC end as the resolved UTC start plus 15 elapsed minutes. It SHALL require each exported end label to equal the naïve start label plus 15 minutes under this CSV profile and SHALL NOT use that label to derive the UTC end.

#### Scenario: Spring clock advance
- **WHEN** a spring transition includes exported `01:45–02:00` followed by `03:00–03:15` on the same local date
- **THEN** the two UTC starts SHALL be 15 minutes apart, the first derived end SHALL be `03:00` in local CEST, and the exported `02:00` end label SHALL remain unchanged

#### Scenario: Fall clock rollback
- **WHEN** two complete ordered `02:00–02:45` blocks occur at the autumn transition
- **THEN** the first block SHALL resolve to CEST and the second to CET, yielding distinct UTC starts in ascending order
- **AND** the first block's `02:45–03:00` record SHALL end at the second `02:00` in local CET while retaining the exported `03:00` label

#### Scenario: Unresolved or invalid time labels
- **WHEN** an autumn block is incomplete or ambiguous, a start is nonexistent in `Europe/Berlin`, or an exported end does not match the label convention
- **THEN** ingestion SHALL report a blocking error without guessing, sorting, or deduplicating the input

### Requirement: Validate explicitly declared UTC coverage

Ingestion SHALL require a caller-supplied, quarter-hour-aligned half-open UTC coverage window with start before end. The UTC starts SHALL match the ordered 15-minute grid in that window. Ingestion SHALL report gaps, duplicate starts, out-of-order starts, off-grid starts, and coverage mismatches as blocking errors when the relevant checks can run.

#### Scenario: Detect a truncated but contiguous file
- **WHEN** the rows are contiguous but omit the first or last expected UTC start
- **THEN** the report SHALL identify missing expected coverage and the operation SHALL return no validated DataFrame

#### Scenario: Detect corrupt cadence independently of end labels
- **WHEN** otherwise well-formed rows contain a genuine UTC gap or duplicate even though their individual end labels look correct
- **THEN** the report SHALL identify the gap or duplicate as a blocking error

### Requirement: Report column-specific numeric warnings

Ingestion SHALL preserve numeric observations and report warnings for literal residual-load `-` tokens, zero or negative primary grid load, and component discrepancies strictly greater than `0.01` MWh in absolute value. Component consistency SHALL compare grid load including pumping against grid load plus pumping without floating-point threshold error.

#### Scenario: Retain signed and zero values
- **WHEN** a file contains residual-load `-`, negative residual load, zero pumped-storage consumption, and non-positive primary grid load
- **THEN** the literal token SHALL be missing with a warning and all numeric observations SHALL remain intact
- **AND** non-positive primary grid load SHALL be reported as a warning, while negative residual load and zero pumping SHALL NOT themselves trigger warnings

#### Scenario: Respect component tolerance
- **WHEN** absolute discrepancies of `0.01` and `0.02` MWh are observed
- **THEN** the `0.01` MWh discrepancy SHALL pass the component check and the `0.02` MWh discrepancy SHALL be a warning

### Requirement: Return a deterministic and auditable validation result

Ingestion SHALL return a structured report for successful and invalid inputs and SHALL expose a validated DataFrame only with no blocking errors. The report SHALL support deterministic JSON serialization and include observed and expected coverage, row and interval counts, per-column quality counts, issue codes, severity, counts and bounded source examples, checks not run, and the SHA-256 of parsed source bytes when readable.

#### Scenario: Repeat an identical validation run
- **WHEN** the same source, inputs, and runtime environment are used twice
- **THEN** the JSON report SHALL be identical, with no run-specific timestamps
- **AND** the report SHALL identify the timezone-data source or version when determinable and explicitly mark unavailable provenance or version information as unknown

#### Scenario: Identify the parser and runtime
- **WHEN** ingestion produces a validation report
- **THEN** the report SHALL include the SMARD parser profile identifier and version, the running Python implementation and version, and the pandas version used for ingestion

#### Scenario: Warnings versus blocking errors
- **WHEN** only warnings occur
- **THEN** the operation SHALL return the validated frame and warning report
- **WHEN** blocking errors prevent a dependent check from running
- **THEN** the operation SHALL return no validated frame, report the error, and identify the dependent check as not run

### Requirement: Provide reproducible execution and dataset documentation

The project SHALL provide `main.py` as a documented entry point for running validation with an explicit input path and coverage and producing the JSON report. Documentation SHALL explain how to run ingestion and pytest and SHALL record snapshot provenance and licensing in `data/README.md`.

#### Scenario: Run validation from the repository root
- **WHEN** the documented command is run with the project environment and valid arguments
- **THEN** it SHALL emit the JSON report and signal failure with a nonzero exit status for blocking validation errors, but not for warnings alone

#### Scenario: Identify the published snapshot
- **WHEN** a reader consults `data/README.md`
- **THEN** it SHALL identify the owner-confirmed source, region, category, period, resolution and single-export method, the raw filename and SHA-256, retrieval date if supplied or explicitly unknown, and the CC BY 4.0 license, required `Bundesnetzagentur | SMARD.de` attribution, and source link
- **AND** it SHALL retain the unresolved discrepancy with SMARD's documented two-year single-file limit
