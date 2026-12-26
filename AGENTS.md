# Repository guide

## Project context

- *Electricity Consumption Forecasting in Germany* is an academic Advanced Analytics project. The intended input is SMARD actual electricity consumption from January 2021 through November 2026 at 15-minute resolution. This is planned input, not a local fixture; verify coverage, resolution, and other characteristics against the actual data before treating them as facts.
- `main.py` is a PyCharm starter stub, not a forecasting entry point. There is no test suite yet; pytest is installed as a project dependency.

## Spec-driven development

- The project uses OpenSpec’s `spec-driven` schema (`openspec/config.yaml`). Use the configured `openspec` / `openspec-*` skills for spec work; active changes live in `openspec/changes/` and canonical specs in `openspec/specs/`.
- Use OpenSpec for substantive changes. Prepare the proposal, specifications, design, and tasks for review, and obtain human approval before implementation.
- Keep specifications and implementation in sync. Mark tasks complete only after verifying the work against the approved specifications.

## Data handling

- Preserve raw data unchanged. Validate timestamps, units, missing values, duplicates, and sampling intervals. Explicitly investigate timezone conventions and daylight-saving transitions.
- Document preprocessing decisions and any exclusions. Never fabricate missing observations or silently discard data.

## Forecasting and evaluation

- Keep splits chronological and never randomly shuffle time-series observations for evaluation. Prevent leakage by fitting preprocessing and models on training data only and using only information available at each forecast origin.
- Establish appropriate baselines before evaluating advanced models. Compare models on the same evaluation periods with the same metrics, and document their assumptions and limitations.
- Agree on the final model selection and forecasting horizon through OpenSpec.

## Code and testing

- Prefer modular, readable Python with clear function names, type hints where useful, and docstrings that explain non-obvious behavior. Add pytest tests for new or changed behavior.
- The local `.venv` uses CPython 3.15.2; use `./.venv/bin/python` from the repository root rather than assuming `python3` targets it. Dependency pins are in `requirements.txt`.
- Run relevant pytest tests before reporting implementation as complete.
- Never claim tests passed unless they were actually executed successfully.

## Git workflow and human oversight

- Keep the main branch runnable.
- Use a separate Git branch for substantive OpenSpec changes.
- Review changes before committing.
- Do not stage or commit without human approval.
- Never push automatically.
- Never bypass denied tool permissions.

## Reproducibility

- Document data sources, dependencies, assumptions, and execution instructions.
- Ensure analytical results are reproducible.
- Clearly distinguish verified results from assumptions and planned work.

## OpenCode permissions

- OpenCode approvals are defined in `opencode.json`. Use the native editing tool and respect denials. These exact environment checks are already allowlisted:
  - `./.venv/bin/python -I -B -S --version`
  - `./.venv/bin/python -I -B -c "from importlib.metadata import version; print(version('pytest'))"`
  - `PIP_CONFIG_FILE=/dev/null ./.venv/bin/python -I -B -m pip --isolated --disable-pip-version-check --no-cache-dir check`
