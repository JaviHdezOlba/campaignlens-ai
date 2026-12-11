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
- **F2A and F2B are implemented locally.** F2B uses OpenAI Responses with Structured Outputs and is tested with mocks. Live API verification is pending. Route all generated SQL through the F2A SQLGlot validator and in-memory DuckDB executor. Never execute arbitrary Python.
- Never claim tests/deploy/LLM work without executing and verifying them.
- Work on small increments, run tests before reporting. Preserve a clear list of modified files and risks.
- Do not publish or deploy without explicit instruction.
