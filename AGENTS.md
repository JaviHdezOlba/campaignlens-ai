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
- In this starter, **LLM/SQL are not implemented**. Before F2, obtain approval and choose a current model/provider. F2 must validate structured SQL with AST allowlists and use DuckDB in memory; no arbitrary Python execution.
- Never claim tests/deploy/LLM work without executing and verifying them.
- Work on small increments, run tests before reporting. Preserve a clear list of modified files and risks.
- Do not publish or deploy without explicit instruction.
