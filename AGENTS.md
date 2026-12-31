# Repository guide

## Project and current state

*Electricity Consumption Forecasting in Germany* is an academic Advanced Analytics
project. `main.py` validates SMARD actual-consumption quarter-hour CSV exports;
`smard/` contains the ingestion, timestamp, and validation modules.

The pipeline leaves source files unchanged, preserves row order and original
timestamp labels, resolves Europe/Berlin daylight-saving transitions, and checks
the declared UTC quarter-hour coverage. The CLI reports blocking errors and quality
warnings in deterministic JSON. Requirements are in
`openspec/specs/smard-data-ingestion/spec.md`. See `data/README.md` for the
snapshot's provenance, checksum, attribution, and unresolved export-limit
discrepancy. Verify other exports independently.

Pytest covers synthetic ingestion, CLI, timestamp, and validation cases, plus an
opt-in test of the original snapshot. EDA, preprocessing, forecasting, evaluation,
and visualization are future work.

## OpenSpec and human approval

- Use the `spec-driven` workflow in `openspec/config.yaml` for substantive changes.
  Read the relevant canonical specs and use the matching OpenSpec skills.
- Start in Plan. Investigate with native read, glob, and grep, the three allowed
  OpenSpec discovery commands, or read-only Explore. Draft in the conversation.
  Get explicit approval before scaffolding a change or writing its proposal,
  delta specs, design, or tasks. The human switches to Build for authorized writes.
- Present the complete plan for separate implementation approval. Implement
  only the approved scope and ask before expanding it. Verify the work and run
  relevant tests before marking tasks complete. Obtain approval for the first
  concrete EDA, training, or analysis command and its output paths.
- Get separate approval for canonical sync. Name the change, target capabilities,
  and proposed delta. Use the sync skill and one-time native edit approval to
  merge only the approved requirements. Review the diff and run
  `openspec validate --specs`.
- Get separate approval to archive. Confirm the local OpenSpec root and verify
  artifacts, tasks, tests, and archive-target collisions. Review archive guidance
  and applicable lifecycle actions. Verify the approved delta is already synced
  or that there is no delta. With one-time approval, run
  `openspec archive <change-id> --skip-specs --yes`. Verify the intended move
  and check that prior archives and canonical specs were unchanged. Do not
  hand-move or rewrite archived artifacts.

## Code layout and generated outputs

Keep ingestion in `smard/`. For approved future work, put Python modules under
`forecasting/`, grouped by `eda`, `preprocessing`, `models`, `evaluation`, and
`visualization` as needed. Put tests and synthetic fixtures under `tests/` and
human-authored methods and reproduction notes under `docs/`. Create directories
when approved work needs them.

Use explicit paths for generated outputs: derived datasets in `data/processed/`,
EDA summaries in `artifacts/eda/`, figures in `artifacts/figures/`, metrics in
`artifacts/metrics/`, and validation reports in `artifacts/validation/`. These
destinations are for approved runs. Never write into `data/raw/` or redirect
output to an input file. Record source versions, assumptions, parameters,
exclusions, and reproduction commands.

## Forecasting and evaluation

Keep splits chronological. Fit preprocessing and models on training data only,
and use only information available at each forecast origin. Do not invent
missing observations or silently remove data. Establish baselines, compare models
on the same evaluation periods and metrics, and document trade-offs. Agree on
forecast horizons and final model selection through OpenSpec.

## Python and tests

Use `./.venv/bin/python` from the worktree root and keep dependency pins in
`requirements.txt`. Add tests for changed behavior. Keep the default suite under
`tests/` and use synthetic inputs for routine tests.

Default suite (the snapshot test should skip):

```bash
SMARD_FULL_SNAPSHOT=0 PYTEST_ADDOPTS= PYTEST_PLUGINS= ./.venv/bin/python -E -B -m pytest --disable-plugin-autoload -p no:cacheprovider tests
```

Opt-in snapshot test, when the original snapshot is present and the task calls
for snapshot verification:

```bash
SMARD_FULL_SNAPSHOT=1 PYTEST_ADDOPTS= PYTEST_PLUGINS= ./.venv/bin/python -E -B -m pytest --disable-plugin-autoload -p no:cacheprovider tests/test_smard_snapshot.py
```

Report what ran and distinguish a pass, skip, failure, and test not run.
Pytest executes editable Python code. An allowlisted command is not an OS-level
sandbox; run reviewed code and use isolation where enforcement is required.

## Permissions and Git

- Use native editing tools for approved repository changes. Enable routine
  Build automation after verifying that V2 `patch` checks rename destinations.
  Never follow symlinks into protected locations or use shell or Python to
  bypass a native denial.
- Keep secrets out of the searchable worktree. Protect raw data, permission
  configuration, repository instructions, Git internals, and archived specs.
- Use one-time approvals for OpenSpec writes, dependency changes or installs,
  network calls, unfamiliar shell commands, and Git staging or commits. Do not
  use **Allow always** or launch OpenCode with `--auto`.
- Use a separate branch for substantive changes; have the human prepare or switch
  it through an authorized workflow. Review the diff before requesting approval
  to stage or commit. Keep the main branch runnable and never push automatically.
