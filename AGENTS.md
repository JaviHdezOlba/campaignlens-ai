# Repository instructions for Codex

Read `docs/SPEC.md` before implementing features. The official BIG school deliverables are summarized in README.

## Commands
- Install: `python -m pip install -e ".[dev]"`
- Run: `python -m streamlit run app.py`
- Tests: `python -m pytest -q`
- Regenerate demo: `python scripts_generate_demo.py`

## Engineering contract
- Scope: Python monolith using Streamlit/Pandas. No login, RAG, autonomous agents, external campaign APIs, persistent database, or containerized infrastructure without justification.
- Keep data analysis deterministic. KPI ratios are sums over sums; zero denominator -> `None` and `N/D` in UI.
- Use only synthetic demo data. Do not copy company/client data or credentials into code, logs, tests, or Git.
- **F2A and F2B are implemented.** F2B uses OpenAI Responses with Structured Outputs and passed five live integration checks on synthetic data. Formal evaluation belongs to F4. Route all generated SQL through the F2A SQLGlot validator and in-memory DuckDB executor. Never execute arbitrary Python.
- **F3 presents and explains results locally.** Preserve original DuckDB values, assign units only when the SQL expression establishes them, and keep explanations grounded in the returned rows. Bind the latest result to its submitted question and dataset. Only an explicit query submission may call the provider. Use mocks for automated tests and local verification.
- Never claim tests/deploy/LLM work without executing and verifying them.
- Work on small increments, run tests before reporting. Preserve a clear list of modified files and risks.
- Do not publish or deploy without explicit instruction.
