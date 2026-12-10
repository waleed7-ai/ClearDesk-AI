# System architecture

## Design

A modular Python application separates presentation, AI inference, deterministic workflow rules, persistence and analytics. Streamlit provides the workspace; SQLite provides local relational persistence. Gemini is an external dependency, not the authority for workflow decisions.

| Component | Responsibility |
|---|---|
| `app.py`, `src/ui/` | Navigation, submission, case management, review, analytics, policies and governance |
| `src/config.py`, `src/models.py` | Environment configuration and validated domain models |
| `src/document_processor.py` | Bounded PDF/TXT text extraction; no OCR |
| `src/ai_classifier.py` | Structured classification, uncertainty and suspicious-instruction indicators, bounded retries |
| `src/policy_retriever.py` | Category-based local policy retrieval and department mapping |
| `src/recommendation_engine.py` | Structured recommendations, policy ID validation and safeguards |
| `src/workflow_engine.py` | Case lifecycle and human review orchestration |
| `src/database.py` | Persistence, transactional updates, audit and analysis history |
| `src/analytics.py` | Operational metrics and metadata exports |
| `scripts/`, `tests/` | Synthetic evaluation and automated regression testing |

## Assessment sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Streamlit
    participant W as Workflow
    participant DB as SQLite
    participant AI as AI pipeline
    participant G as Gemini
    User->>UI: Submit synthetic request
    UI->>W: Validated request
    W->>DB: Create case and audit event
    W->>DB: Mark processing with attempt ID
    W->>AI: Analyse request
    AI->>G: Structured classification
    G-->>AI: Category and risk indicators
    Note over AI: Retrieve local category and governance policies
    AI->>G: Structured recommendation
    G-->>AI: Recommendation
    AI-->>W: Validated advisory assessment
    W->>DB: Save result and pending review
    User->>UI: Record human decision
    UI->>W: Review action
    W->>DB: Guarded transition and audit
```

Failure paths record controlled processing failure. Attempt IDs prevent stale results overwriting newer processing; review version checks guard stale decisions. Additional information can trigger reanalysis, retaining prior assessments. Interrupted processing supports manual recovery after the configured recovery interval.

## Lifecycle

Submitted → Processing → Pending Review. Processing may fail. Review may request information, reassign, approve or reject subject to guards. Additional information returns the case for processing. Approved cases may be completed internally. Suspicious instructions and unresolved missing information restrict ordinary approval. Simulated manager verification records evidence separately; it does not independently authenticate it.

## Data and reliability

SQLite stores case metadata, requests, assessments, review events and history. Analytics reads operational records; the benchmark bypasses operational persistence. Two sequential Gemini calls are normally required per assessment. HTTP 429 backoff is 30/60 seconds; other retryable errors use 1/2 seconds, with at most three application attempts per generation. SDK behavior may add latency. Synchronous inference can block the UI. Local storage does not prevent external transmission of request text to Gemini.

## Deployment boundary

Local educational prototype, not a production service. Production would require authentication, authorization, independent evidence validation, managed secrets, retention, monitoring, tamper-resistant audit, asynchronous jobs, quota controls and security testing.
