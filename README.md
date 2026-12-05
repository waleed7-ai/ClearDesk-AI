# ClearDesk AI

**Intelligent Enterprise Operations & Workflow Automation**

ClearDesk AI is an AI-powered enterprise operations platform designed to streamline internal service requests, document processing, human-reviewed recommendations and operational workflows.

The project explores how large language models can be integrated with conventional software systems to support reliable, auditable and responsible enterprise automation.

## Project Status

🚧 Active development — Version 0.1.0

## Implemented Features

- Gemini API integration and structured JSON generation
- Centralised application configuration
- Pydantic-based data validation
- SQLite database with relational tables
- Persistent case creation and retrieval
- Unique case reference generation
- Case status filtering
- Case creation audit logging
- Automated database tests

## Planned Features

- PDF document intelligence
- AI-powered request classification
- Policy-grounded recommendations
- Human approval centre
- Automated workflow execution
- Operational analytics dashboard
- Excel reporting
- Microsoft Power BI and Power Automate integration exploration
- AI evaluation and responsible AI documentation

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application development |
| Google Gemini API | AI processing |
| Streamlit | Planned application interface |
| SQLite | Persistent data storage |
| Pydantic | Data validation |
| Pandas | Data processing and analytics |
| PyMuPDF | Document extraction |
| Plotly | Planned analytics visualisation |
| Pytest | Automated testing |
| Git and GitHub | Version control |

## Development Setup

Clone the repository:

```bash
git clone https://github.com/waleed7-ai/ClearDesk-AI.git
cd ClearDesk-AI
```

Create a Python 3.13 virtual environment:

```bash
python -m venv .venv
```

Activate the environment on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements-lock.txt
```

Copy `.env.example` to `.env` and configure your own Gemini API key.

Initialize the database:

```bash
python -c "from src.database import db; db.initialize()"
```

## Testing

Run the automated database tests:

```bash
python -m pytest tests/test_database.py -v
```

## Responsible AI

ClearDesk AI is designed around human oversight, validated AI outputs, controlled workflow execution and auditability.

The project uses synthetic data and fictional enterprise policies. It does not use confidential banking information and is not affiliated with any financial institution.

## License

MIT License.