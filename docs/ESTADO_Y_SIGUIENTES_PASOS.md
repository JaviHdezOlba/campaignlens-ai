# CampaignLens AI — F0/F1 status and Codex handoff

## Scope implemented
- CSV data contract, validation and warnings.
- Deterministic fixed-seed synthetic dataset.
- KPI engine with documented definitions.
- Dashboard UI with KPIs, 2 simple plots, data preview.
- Unit tests for ingestion and KPI engine.

## What the user should verify in VS Code
1. Extract zip to a project folder (`campaignlens-ai`).
2. Open it in VS Code with a Python environment (`python -m venv .venv`).
3. Install: `python -m pip install -e ".[dev]"`.
4. Run tests: `python -m pytest -q`.
5. Run app: `python -m streamlit run app.py`.
6. Click demo button; inspect KPIs/charts, then upload an invalid CSV and check errors.
7. Report any traceback and the test summary before proceeding.

## Next Codex task (after verified F1)
Review F0/F1 against `docs/SPEC.md` and `AGENTS.md`. Fix any observed issues without adding new features. Then design and implement F2 behind a clearly bounded interface: LLM structured JSON output -> AST validation (SQLGlot), safe read-only DuckDB in-memory querying, output row caps, no external file/network access via SQL, and explicit error states. Do not publish, call paid APIs without authorization, or add features outside v1 scope. Define deterministic fake-LLM tests before calling a real provider. List every verification executed and all unresolved risks.

## Obligatory non-code deliverables later
Public GitHub, final README, slides link and narrated screen-capture video link; deployment URL if available. Confirm cohort deadline; supplied PDF mentions a past date (2026-07-20).
