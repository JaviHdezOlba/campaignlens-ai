# CampaignLens AI

**TFM · Máster en Desarrollo con IA E.3 · BIG school**

Web app for **descriptive analytics of digital advertising campaigns**. Load a canonical CSV or the reproducible synthetic demo, review 14 aggregate KPIs and ask questions in Spanish. F2A validates and runs SQL locally. F2B generates SQL with OpenAI. F3 adds Spanish result formatting, local explanations and charts for compatible results.

## Functions currently included

- Load a bundled **synthetic, deterministic** campaign dataset or a UTF-8 comma-delimited CSV (max 10 MiB).
- Validate headers, required columns, ISO dates, nonempty categorical values, nonnegative integer counts and nonnegative monetary values.
- Warn (without rejecting) when clicks > impressions or conversions > leads.
- Calculate impressions, clicks, spend, leads, conversions, revenue, CTR, CPC, CPM, CPL, CPA, click-to-lead rate, lead-to-conversion rate and ROAS from **ratios of sums**.
- Show a dashboard with aggregate KPIs and two Plotly charts. No real client data is included.
- Execute restricted analytical SQL over a validated DataFrame using DuckDB in memory and SQLGlot for structural validation.
- Ask a question in Spanish and inspect the resulting table and generated SQL. The dashboard works without an API key.
- Move between the uploaded CSV and the synthetic demo. The analysis view presents the latest matching result with the question that was run.

## Technologies

Python 3.11–3.14, Streamlit 1.68+, Pandas, Plotly, DuckDB, SQLGlot, the OpenAI Python SDK, Pydantic and Pytest.

## Setup

From the repository root, with a supported Python environment:

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
# source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m streamlit run app.py
```

For Windows, if `python` resolves to an unexpected version, use `py -3.13 -m venv .venv` if installed. After launching, click **«Explorar la demostración»** or upload a CSV through **«Gestionar datos»**.

Tests (no LLM/API credentials needed):

```bash
python -m pytest -q -W error
```

Recreate the deterministic example data:

```bash
python scripts_generate_demo.py
```

## CSV contract

UTF-8, comma delimiter, decimal dot, one record per date/campaign/channel; nine required fields:

| Field | Type |
|---|---|
| `date` | ISO date `YYYY-MM-DD` |
| `campaign`, `channel` | Nonempty strings |
| `impressions`, `clicks`, `leads`, `conversions` | Nonnegative signed 64-bit integer |
| `spend`, `revenue` | Nonnegative EUR amount |

Additional CSV fields are accepted and discarded before analysis. Invalid required records are rejected with column and line information. Ratios with a zero denominator are displayed as `N/D` in the dashboard and returned as `None` by the SQL module.

**Metrics:** CTR = clicks/impressions; CPC = spend/clicks; CPM = 1,000·spend/impressions; CPL = spend/leads; CPA = spend/conversions; click→lead = leads/clicks; lead→conversion = conversions/leads; ROAS = revenue/spend. Each uses **sum over sum**, not mean of row-level ratios. All financial figures assume EUR.

## F2A SQL engine

Run the five [example queries](src/campaignlens/demo_queries.py) in a Python shell started from the repository root after installation.

```python
from campaignlens.data_loader import load_campaign_csv
from campaignlens.db import execute_query
from campaignlens.demo_queries import DEMO_QUERIES

frame = load_campaign_csv("data/demo_campaigns.csv")
for name, sql in DEMO_QUERIES.items():
    result = execute_query(frame, sql)
    print(name, result.columns, result.rows)
```

| Example | Expected result on the bundled 840 rows |
|---|---|
| Highest campaign spend | Brand - Search, €59,450.79 |
| Best channel CTR | Search, 5.7139% (the SQL result is a fraction) |
| CPL by campaign | Eight campaigns, including €9.29 for Brand - Search |
| Monthly spend | Eleven months, including €21,611.85 in January 2026 |
| Highest channel ROAS | Search, 4.0105× |

`execute_query` returns column names and rows, including column names for empty results. SQL `NULL` becomes Python `None`. Use `NULLIF(SUM(denominator), 0)` in ratios of sums to express how undefined ratios should be handled. The ranking examples exclude groups with a zero denominator. Invalid queries raise `SQLValidationError`. DuckDB execution failures raise `QueryExecutionError`.

The policy allows a single `SELECT` from `campaigns` over the nine canonical columns. It accepts filters, grouping, aggregate filters, ordering and arithmetic. The function allowlist includes `SUM`, `AVG`, `MIN`, `MAX`, `COUNT`, `NULLIF`, `COALESCE`, `ROUND`, `ABS`, `DATE_TRUNC` (day through year using approved units) and casts to a small set of date and numeric types. Use explicit columns or `COUNT(*)`. CTEs, subqueries, joins, set operations, window functions, qualified table names and external or administrative operations are rejected.

The validator caps input at 8,192 characters and output at 1,000 rows. It retains smaller nonnegative integer `LIMIT` values and rejects limits outside DuckDB's signed `BIGINT` range. Specify `ORDER BY` and tie-breakers when row order matters.

## F2B questions in Spanish

Set `OPENAI_API_KEY` in the environment of the process that starts Streamlit. The optional `OPENAI_MODEL` variable defaults to `gpt-6.2-sol`. Select a model that supports Responses and Structured Outputs. Use a valid OpenAI API key with access to that model and available quota. [OpenAI model capabilities](https://developers.openai.com/api/docs/models/gpt-6.2-sol)

In Windows PowerShell, read the key without leaving its value in shell command history.

```powershell
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'OpenAI API key' -AsSecureString)).Password
$env:OPENAI_MODEL = 'gpt-6.2-sol'
python -m streamlit run app.py
```

Load the synthetic demo, select an example or type a question, and click **«Ejecutar consulta»**. Selecting an example just fills the input. The table shows DuckDB results and the **«SQL generado»** expander shows the model's proposal. F2A validates the proposal, regenerates it and applies the row cap before execution.

| Question | Reference result on the synthetic demo |
|---|---|
| ¿Qué campaña tiene mayor inversión? | Brand - Search, €59,450.79 |
| ¿Qué canal tiene mejor CTR? | Search, 0.0571385 as a fraction |
| ¿Cuánto se invirtió en enero de 2026? | €21,611.85 |

The app validates a Pydantic contract for `sql` and `out_of_scope` responses. It treats refusals, incomplete responses, invalid output and provider errors as controlled failures. The tests simulate OpenAI transport and check execution on local data. They do not measure live-model accuracy. [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)

F2B passed five live integration checks on the synthetic demo. They covered highest campaign spend, best channel CTR, January 2026 spend, best channel ROAS and an out-of-scope prediction question. These checks cover representative flows. The fixed-protocol evaluation is documented in F4.

Questions are limited to 500 characters. The request has a 2,048 output-token budget, a 15-second SDK network timeout and at most one SDK retry on eligible errors. DuckDB's five-second execution deadline applies separately. Live API use can incur charges, including work repeated on a retry.

## F3 results and dashboard

- Both views show the active source, date range and dataset counts. **Resumen** highlights spend, revenue, ROAS and CTR above the two investment charts and groups the remaining ten KPIs below. The validated source rows are available in **«Datos originales del CSV»**.
- **Consultas con IA** pairs a multiline question composer with a report containing the explanation, table, any chart and the generated SQL. The result is associated with the submitted question and a fingerprint of the active source. Changing the dataset clears it. Editing the question hides a result for another question. Use the top navigation to return to the dashboard. [Workspace design and validation](docs/F4_5_DESIGN.md)
- Metrics are formatted in Spanish when their SQL expression matches a supported definition, for example `5,71 %`, `4,01x` and `59.450,79 €`. Aliases stay visible. Unrecognized expressions use generic formatting. **Ver valores originales** shows the unrounded DuckDB values and ISO dates.
- Brief deterministic explanations cover clearly identified rankings and single spend or revenue totals, with separate messages for empty results and out-of-scope questions. Other successful results receive a neutral message. Explanations use the returned rows and SQL structure and run locally.
- Automatic Plotly charts show bars for a category and a numeric measure, or lines for a date and a numeric measure. Charts require at least two defined values and distinct dimension values. The bar chart is capped at 30 categories for readability. Ambiguous shapes and integers beyond exact browser precision stay in the table.

## F4 reproducible evaluation

`python -m campaignlens.benchmark` runs the fixed 20-question suite offline with a simulated provider, an independent Pandas oracle and the standard SQL execution pipeline. It writes the reference answers and per-case outcomes to `benchmark-results/offline/`. Running the live benchmark again requires explicit cost authorization. [Methodology and commands](docs/F4_EVALUATION.md)

The 11 December 2026 live run passed **20/20 cases** on the frozen synthetic dataset, including **3/3 analytical examples in the prompt**, **13/13 other analytical cases** and **4/4 out-of-scope cases**. The 100% result applies to this protocol. Generalization to other questions and datasets remains unmeasured. [Technical results](docs/F4_RESULTS.md) · [Audited run evidence (JSON)](docs/evidence/f4_live_2026-12-11.json)

## F4.1 quality, security and CI

GitHub Actions runs Ruff and the full test suite on Python 3.12 and 3.13 for pushes to `main` and pull requests targeting `main`. The tests treat warnings as errors, report branch coverage and use simulated provider responses without OpenAI credentials. Locally, after installing the development dependencies, run the same checks.

```bash
python -m ruff check .
python -m pytest -q -W error --cov=campaignlens --cov=app --cov-branch --cov-report=term-missing
```

See the [quality and security report](docs/F4_1_QUALITY_SECURITY.md) for per-module coverage, dependency audit results and reproduction commands.

## Structure

```text
app.py                       Streamlit UI
src/campaignlens/schema.py   Canonical CSV schema
src/campaignlens/data_loader.py CSV validation and quality warnings
src/campaignlens/metrics.py  KPI functions
src/campaignlens/charts.py   Deterministic charts
src/campaignlens/db.py       In-memory SQL execution
src/campaignlens/sql_validator.py SQLGlot query policy and row limit
src/campaignlens/demo_queries.py Five reproducible analytical queries
src/campaignlens/llm_client.py OpenAI Responses request and structured result validation
src/campaignlens/analysis.py  Natural-language analysis through the F2A executor
src/campaignlens/presentation.py Spanish formatting and SQL projection metadata
src/campaignlens/explanations.py Deterministic result summaries
data/demo_campaigns.csv      Synthetic dataset
scripts_generate_demo.py     Fixed-seed generator
tests/                      Unit tests
docs/SPEC.md                 Full project specification
docs/PROMPT_ORIGINAL_CODEX.md Original F0 prompt
AGENTS.md                    Instructions for Codex
```

## Limitations, security, and privacy

- DuckDB executes the validated AST's regenerated SQL on a fresh in-memory connection with only the canonical DataFrame registered. Configuration disables external access, implicit Python replacement scans, automatic extension installation and loading, and disk spill.
- DuckDB applies its native 5-second query execution timeout. A timed-out query raises `QueryExecutionError`. CSV loading and SQL validation are outside this deadline. [DuckDB 2.0 execution timeout](https://duckdb.org/docs/2.0/configuration/pragmas#maximum-execution-time)
- DuckDB and SQLGlot run inside the application process. A query may scan or aggregate the full input to produce the capped output. The 256 MB memory setting applies to engine-managed memory. Public execution of untrusted SQL would require separate process isolation and enforced resource limits. [DuckDB security guidance](https://duckdb.org/docs/current/operations_manual/securing_duckdb/overview)
- The Streamlit server processes uploaded CSVs and DuckDB results. On Community Cloud this processing takes place on the remote server. OpenAI receives the submitted question and static schema, metric definitions and SQL instructions. CSV rows and query results are excluded from the request, which sets `store=false`. Use synthetic CSVs and keep sensitive data out of questions.
- The F2B live checks covered five cases. F4 documents the offline checks and the completed live run on the fixed set. Deployment, slides and the demonstration video are pending.

## F5A deployment preparation

For a production-only installation from the repository root, use Python 3.12 and run `python -m pip install -r requirements.txt`. The requirements file installs the package and its runtime dependencies from `pyproject.toml`. The initial Community Cloud deployment starts with the dashboard and uploads available, and with AI queries disabled. See the [deployment and server secrets guide](docs/F5_DEPLOYMENT.md).

## TFM submission requirements and outstanding work

BIG school requires detailed README, GitHub repository (public unless justified), presentation slides and a recorded explanation **with screen capture**. A working deployment is recommended, not strictly imposed in the supplied document. Include links for GitHub, slides, video and optional deployment in this README and the submission form. Login test credentials are needed only if login is added (not planned). The supplied PDF states 20 July 2026; verify the deadline for the actual cohort.

## Project links

- GitHub repository: [CampaignLens AI](https://github.com/JaviHdezOlba/campaignlens-ai)
- Running demo: _pending deployment_
- Presentation slides: _pending_
- Video with screen capture: _pending_
