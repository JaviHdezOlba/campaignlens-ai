# CampaignLens AI

**TFM · Máster en Desarrollo con IA E.3 · BIG school**

Prototype web app for **descriptive analytics of digital advertising campaigns**. It accepts a canonical CSV, computes aggregated campaign KPIs deterministically and displays an exploratory dashboard. A guarded LLM → SQL → DuckDB natural-language query service is planned for F2; **it is not implemented yet**.

> Status (starter package, December 2026): F0 and local F1 implementation prepared. Core data/metric tests run in the preparation environment. A full Streamlit browser smoke test is still required on the user's machine before accepting the UI.

## Functions currently included

- Load a bundled **synthetic, deterministic** campaign dataset or a UTF-8 comma-delimited CSV (max 10 MiB).
- Validate headers, required columns, ISO dates, nonempty categorical values, nonnegative integer counts and nonnegative monetary values.
- Warn (without rejecting) when clicks > impressions or conversions > leads.
- Calculate impressions, clicks, spend, leads, conversions, revenue, CTR, CPC, CPM, CPL, CPA, click-to-lead rate, lead-to-conversion rate and ROAS from **ratios of sums**.
- Show a dashboard with aggregate KPIs and two Plotly charts. No real client data is included.

## Technologies

Python 3.11–3.14; Streamlit; Pandas; Plotly; Pytest. Intended F2 technologies: configurable LLM API, SQLGlot, DuckDB.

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

For Windows, if `python` resolves to an unexpected version, use `py -3.13 -m venv .venv` if installed. After launching, click **«Usar dataset sintético de demostración»**.

Tests (no LLM/API credentials needed):

```bash
python -m pytest -q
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
| `impressions`, `clicks`, `leads`, `conversions` | Nonnegative integer |
| `spend`, `revenue` | Nonnegative EUR amount |

Additional CSV fields are accepted but discarded for F1. Invalid required records are rejected with column and line information. Aggregated ratios with zero denominator are not defined (`N/D`).

**Metrics:** CTR = clicks/impressions; CPC = spend/clicks; CPM = 1,000·spend/impressions; CPL = spend/leads; CPA = spend/conversions; click→lead = leads/clicks; lead→conversion = conversions/leads; ROAS = revenue/spend. Each uses **sum over sum**, not mean of row-level ratios. All financial figures assume EUR.

## Structure

```text
app.py                       Streamlit UI
src/campaignlens/schema.py   Canonical CSV schema
src/campaignlens/data_loader.py CSV validation and quality warnings
src/campaignlens/metrics.py  KPI functions
src/campaignlens/charts.py   Deterministic charts
data/demo_campaigns.csv      Synthetic dataset
scripts_generate_demo.py     Fixed-seed generator
tests/                      Unit tests
docs/SPEC.md                 Full project specification
docs/PROMPT_ORIGINAL_CODEX.md Original F0 prompt
AGENTS.md                    Instructions for Codex
```

## Limitations, security, and privacy

- **Not a completed TFM.** AI question answering, protected SQL execution, evaluation benchmark, deployed demo, slides and demonstration video are outstanding.
- No login or credential is needed in F0/F1. No persistence or sending dataset rows to third parties is implemented.
- Prefer public GitHub for the submission. Use no confidential user/client dataset in a public deployment.
- Future F2 LLM integration must protect secrets and restrict generated SQL structurally before execution; using SQLGlot alone does not provide complete isolation.

## TFM submission requirements and outstanding work

BIG school requires detailed README, GitHub repository (public unless justified), presentation slides and a recorded explanation **with screen capture**. A working deployment is recommended, not strictly imposed in the supplied document. Include links for GitHub, slides, video and optional deployment in this README and the submission form. Login test credentials are needed only if login is added (not planned). The supplied PDF states 20 July 2026; verify the deadline for the actual cohort.

## Project links (pending)

- GitHub repository: _pending publication_
- Running demo: _pending deployment_
- Presentation slides: _pending_
- Video with screen capture: _pending_
