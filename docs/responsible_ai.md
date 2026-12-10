# Responsible AI and governance

ClearDesk AI is an independent educational portfolio prototype using fictional enterprise policies and synthetic requests. It is not an HSBC system, a regulatory compliance certification or a production banking application.

## Human accountability

Gemini produces advisory classifications, priorities, summaries and draft responses. Human review is required before approval. Workflow guards restrict state transitions and block ordinary approval for unresolved missing information or recorded suspicious instructions. A narrow simulated manager-verification path records evidence and justification separately from the AI assessment. Reviewer identities and evidence are self-reported, not authenticated or independently validated by the software. Completion is internal case closure; no access is granted, payment made or message sent.

## AI safeguards

Structured outputs are validated with Pydantic. Category-based retrieval supplies fictional policy context, and returned policy IDs are checked against retrieved IDs. Valid IDs do not prove correct policy interpretation. Request and document content is treated as untrusted input; prompt instructions and suspicious-content flags mitigate but cannot eliminate prompt injection. The model can miss risks, hallucinate or misclassify. Reviewers must inspect original content and applicable policies.

## Data handling and traceability

Use synthetic data only. Request content may be sent to the configured Gemini API; local SQLite storage does not mean all processing is local. Keep API credentials in local environment configuration and out of Git. Operational exports omit employee and reviewer names, request text and verification evidence, but metadata can still be sensitive. Audit records and archived analyses support traceability; SQLite logs are not tamper-proof. No production retention or deletion policy is implemented.

## Operational reliability

The workflow supports controlled processing failures, retries, interrupted-processing recovery and stale-result protection. AI latency varies; successful assessment duration is not total resolution time or productivity savings. Automated tests and synthetic demonstrations are evidence of tested behavior, not a guarantee of security, accuracy or availability.

## Before production use

Require authenticated identities, role-based authorization, independent evidence validation, secure storage and transport, managed secrets, retention controls, tamper-resistant audit storage, monitoring, security testing, broader evaluation and formal organizational approval. A dedicated security escalation and clearance process would be needed for flagged cases. Do not deploy with real banking data without these controls and appropriate privacy and compliance review.

## Evaluation evidence and provider constraints

The baseline classified 6/8 completed synthetic scenarios correctly. Two errors were corrected in targeted reruns after prompt refinement. A full final regression was blocked by provider rate limiting, so final-version accuracy remains unknown. Bounded retries recovered from HTTP 503 and 429 in a targeted run but could not overcome sustained quota exhaustion. See the [evaluation report](../reports/evaluation_report.md).
