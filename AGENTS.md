# Repository instructions for Codex

Read `docs/SPEC.md` before implementing features. Use `README.md` for current product capabilities and `docs/ARCHITECTURE.md` for the data and query flow.

## Commands
- Install runtime: `python -m pip install -r requirements.txt`
- Install for development: `python -m pip install -e ".[dev]"`
- Run: `python -m streamlit run app.py`
- Tests: `python -m pytest -q -W error`
- Lint: `python -m ruff check .`
- Offline benchmark: `python -m campaignlens.benchmark`
- Regenerate demo: `python scripts_generate_demo.py`

## Engineering contract
- Scope: Python monolith using Streamlit/Pandas. No login, RAG, autonomous agents, external campaign APIs, persistent database, or containerized infrastructure without justification.
- Keep data analysis deterministic. KPI ratios use sums over sums. A zero denominator or a non-finite ratio returns `None` and displays as `N/D`.
- Use only synthetic demo data. Do not copy company/client data or credentials into code, logs, tests, or Git.
- Route every SQL proposal from OpenAI Responses and Structured Outputs through SQLGlot and the in-memory DuckDB executor. Never execute arbitrary Python. Send only the submitted question and static SQL instructions to OpenAI.
- Keep formatting and explanations deterministic and grounded in DuckDB results. Preserve original values and assign units only when the SQL expression establishes them. Bind the latest result to its submitted question and dataset. Only explicit submission may call the provider.
- Use mocks for automated tests and local verification. Preserve the frozen F4 protocol, data and evidence. Live API calls require explicit authorization.
- The public deployment follows `main` with AI disabled. The private deployment follows `deploy/evaluacion` with server-side credentials and access by invitation. Keep operational settings and secrets outside Git.
- Never claim tests/deploy/LLM work without executing and verifying them.
- Work on small increments, run tests before reporting. Preserve a clear list of modified files and risks.
- Do not commit, push, merge, publish or deploy without explicit authorization.
