# Business requirements

## Purpose and scope

Explore how AI-assisted triage can help internal service teams organise requests while retaining human accountability. The intended benefits are clearer routing, more consistent information gathering and traceable decisions; actual productivity gains have not been measured.

## Stakeholders

- Requester: submits a synthetic request and additional information.
- Operations reviewer: examines recommendations and records decisions.
- Governance reviewer: inspects policies, risk indicators and audit records.
- Operations analyst: reviews aggregate metrics and exports.

These are conceptual roles, not authenticated application roles.

## Functional requirements

| ID | Requirement | Implementation status |
|---|---|---|
| FR-01 | Capture validated requests and unique case references | Implemented |
| FR-02 | Extract bounded text from PDF/TXT | Implemented; no OCR |
| FR-03 | Classify seven request categories and route to responsible teams | Implemented; evaluation limitations apply |
| FR-04 | Retrieve fictional policies and generate structured advisory recommendations | Implemented |
| FR-05 | Require human review and restrict unsafe approval | Implemented with workflow guards |
| FR-06 | Request information, reanalyse and retain prior assessments | Implemented |
| FR-07 | Record review, simulated verification and internal completion | Implemented |
| FR-08 | Provide case search, audit history and operational analytics | Implemented |
| FR-09 | Export operational metadata to CSV/Excel | Implemented |
| FR-10 | Handle transient API errors and interrupted processing | Implemented; availability remains external |
| FR-11 | Integrate directly with Microsoft services | Future work |

## Non-functional requirements

Validate input and output, protect credentials from version control, use synthetic data, preserve traceability, fail safely and provide reproducible tests. Production identity, access control, privacy, availability and performance requirements remain unvalidated.

## Acceptance evidence

119 automated tests passed on 10 December 2026. A synthetic access request was manually demonstrated through submission, additional information, reanalysis, simulated verification, approval and completion. Benchmark results and provider failures are documented separately. These observations do not establish production readiness.

## Out of scope

Real banking data, actual payment/access execution, autonomous approvals, regulatory certification, authenticated enterprise roles and live Microsoft integrations.
