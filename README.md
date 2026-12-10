# ClearDesk AI

**AI-assisted enterprise operations and human-reviewed workflow automation**

ClearDesk AI is an independent portfolio prototype that turns internal service requests into structured, policy-informed assessments and auditable human decisions. It uses synthetic requests and fictional policies only; it is not an HSBC system or a production banking application.

## What it does

- Accepts text requests and extracts text from PDF/TXT attachments with bounded input sizes.
- Classifies requests into seven business categories using Gemini and Pydantic-validated structured outputs.
- Retrieves relevant local policies, routes cases and generates priorities, missing-information lists, risk flags, recommendations and draft responses.
- Supports human review, requests for additional information, reanalysis, simulated evidence verification and internal case closure.
- Stores cases, analysis history and audit events in SQLite; guards workflow transitions and stale processing results.
- Provides operational analytics, CSV/Excel exports, a searchable policy library and an AI governance workspace.
- Handles bounded API retries and controlled processing failures.

## Architecture

```mermaid
flowchart LR
    U[Streamlit workspace] --> W[Workflow engine]
    U --> D[Document processor]
    D --> W
    W --> C[AI classifier]
    C --> G[Gemini API]
    W --> R[Recommendation engine]
    R --> P[Local fictional policies]
    R --> G
    W --> S[(SQLite)]
    S --> A[Analytics and exports]
    A --> U
    U --> H[Human review]
    H --> W
```

Python, Streamlit, Google Gen AI SDK, Pydantic, SQLite, Pandas, PyMuPDF, Plotly, openpyxl and Pytest.

## Run locally

Tested development environment: Windows, Python 3.13.2. Use your own Gemini API key. API availability and quota depend on your project.

```powershell
git clone https://github.com/waleed7-ai/ClearDesk-AI.git
cd ClearDesk-AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
Copy-Item .env.example .env
```

Edit `.env` and replace the placeholder `GEMINI_API_KEY` with your key. The configured model is `gemini-3.5-flash`; use an available compatible model if necessary. Changing models requires reevaluation. Never commit `.env`.

```powershell
python -c "from src.database import db; db.initialize()"
python -m streamlit run app.py
```

## Demonstration

Open Submit Request and use a synthetic example from `data/synthetic_requests/`. Process it, inspect the recommendation, and use the Review Queue to record a human decision. For missing information, request additional details and reanalyse. Review the audit trail in Case Management and the operational metrics in Analytics. Completion is internal only; no external access, payment or message is executed.

## Testing and evaluation

```powershell
python -m pytest tests/ -q
python -m scripts.run_benchmark --request REQ-001
```

The benchmark uses live API calls; avoid running repeatedly when quota is exhausted.

| Evidence (10 December 2026) | Observed result |
|---|---|
| Automated tests | 119 passed in 4.90 s |
| Baseline classification and routing | 6/8 correct across completed baseline runs |
| Targeted prompt refinement | Both previously incorrect cases corrected |
| Baseline valid policy IDs / human review indicator | 8/8 each |
| Baseline mean successful assessment duration | 10.749 s |
| Live retry recovery | HTTP 503 and 429 recovered in one targeted run |
| Final full regression | 0/8 completed due to provider errors; accuracy not measurable |

The eight synthetic cases are developer-defined, not independent validation. No production accuracy, productivity savings or security guarantee is claimed. See [evaluation report](reports/evaluation_report.md) for denominators, raw evidence and limitations.

## Documentation

- [Architecture](docs/architecture.md)
- [Business requirements](docs/business_requirements.md)
- [Responsible AI](docs/responsible_ai.md)
- [Evaluation report](reports/evaluation_report.md)

## Limitations and roadmap

Reviewer identities and evidence are self-reported; no production authentication or RBAC. Audit records are not tamper-proof. AI output may be incorrect, and prompt injection detection is not guaranteed. Gemini receives request content and may be unavailable. Future work: independent evaluation, asynchronous processing, quota-aware scheduling, authenticated review, security escalation and Microsoft Power BI/Power Automate integration. CSV/Excel export is implemented; native Microsoft integrations are not claimed.

## License

MIT (see repository license).
