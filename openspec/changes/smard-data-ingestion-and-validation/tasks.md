# Tasks

## 1. CSV profile and parsing

- [ ] 1.1 Add the `smard/` package and implement strict read-only CSV and field parsing in `ingestion.py`; verify with synthetic pytest cases for BOM, exact ordered headers, wrong record width, empty or unreadable input, invalid encoding, midnight and noon, invalid dates, grouping, decimal format, and the column-specific `-` token.
- [ ] 1.2 Preserve source record numbers, local timestamp labels, order, and MWh. Verify record traceability and that the SHA-256 corresponds to the input bytes and remains unchanged after validation, including failed validation.

## 2. Timestamp resolution and coverage

- [ ] 2.1 Implement Berlin localization and UTC interval derivation in `timestamps.py`; verify ordinary intervals, both DST transitions, exact UTC values and derived ends, incomplete autumn blocks, nonexistent starts, and mismatched raw end labels using synthetic tests.
- [ ] 2.2 Enforce explicitly supplied UTC coverage and check cadence, duplicates, order, grid alignment, and boundaries; verify with synthetic tests for genuine gaps, duplicate UTC starts, reordered rows, off-grid values, invalid bounds, and truncated but contiguous input.
- [ ] 2.3 Track the source of the timezone rules used and its version where known; verify with tests for known provenance, unknown version metadata, and unavailable rules.

## 3. Validation result and user entry point

- [ ] 3.1 Implement column-level counts and diagnostics in `validation.py` and assemble the public result in `ingestion.py`; verify warnings for residual-load `-`, zero and negative primary grid load, and component discrepancies above `0.01` MWh. Verify exact tolerance at `±0.01` and `±0.02` MWh and preservation of zero pumping and negative residual load.
- [ ] 3.2 Implement stable JSON serialization, bounded record examples, skipped-check reporting, and parser profile and runtime version metadata. Use synthetic integration tests to assert the parser profile identifier and version and the actual Python implementation/version and pandas version in successful and blocking-error reports. Verify that two identical runs match and that warnings allow a validated frame while blocking errors withhold it.
- [ ] 3.3 Add the `main.py` entry point using the standard library and document the input, required UTC bounds, stdout redirection, and pytest commands in `README.md`; verify the documented execution pattern with a synthetic file and test exit status for warnings and blocking errors.

## 4. Snapshot provenance and integration

- [ ] 4.1 Add `data/README.md` with owner-confirmed provenance, export settings, the raw filename and measured SHA-256, retrieval date marked unknown, CC BY 4.0 attribution and source links, and the unresolved two-year limit discrepancy; verify the documented checksum against the raw bytes.
- [ ] 4.2 Add and document an opt-in integration test of the local snapshot using the explicit UTC window `[2020-12-31T23:00:00Z, 2026-11-30T23:00:00Z)`. Verify the documented checksum, 207,360 rows, no UTC gaps or duplicate starts, 12 expected DST end-label differences, and three residual-load missing values. Keep those expected counts out of general ingestion logic.
- [ ] 4.3 Run the default pytest suite using `./.venv/bin/python -m pytest` and run the documented opt-in test if the snapshot is available. Report failures or skips and confirm the raw checksum is unchanged.
- [ ] 4.4 After implementation validation, obtain human review of the implementation against the approved specifications, the pytest results and generated validation report, and the Git diff and changed files. Confirm that the original dataset's SHA-256 still matches the recorded checksum. Leave this task unchecked and do not archive or integrate the change in Git until explicit human approval is recorded.
