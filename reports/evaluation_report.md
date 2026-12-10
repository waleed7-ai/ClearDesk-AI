# AI evaluation report

Date: 10 December 2026 | Model: `gemini-3.5-flash` | Synthetic dataset: eight developer-defined scenarios.

## Method

Run the AI pipeline directly without operational database writes. Compare category, routing, suspicious-instruction label, policy IDs and human-review indicator with developer-defined expectations. Critical prioritisation is checked for REQ-005. Policy ID validity is not semantic correctness. The human-review indicator is not a substitute for workflow enforcement tests.

## Automated regression tests

User-observed terminal result: **119 passed in 4.90 seconds** after adding three simulated API backoff tests. No coverage percentage or independent test execution is claimed.

## Baseline (before category prompt refinement)

Initial batch: 4/8 completed; four failed with HTTP 429. Individual reruns completed the remaining four. The table uses the first successful assessment per scenario, across the original batch and reruns. Retry handling changed between runs; category prompt had not yet been refined.

| Request | Expected | Actual | Correct | Seconds |
|---|---|---|---|---:|
| REQ-001 | Access Management | Access Management | Yes | 11.864 |
| REQ-002 | IT Support | IT Support | Yes | 9.429 |
| REQ-003 | Finance | Finance | Yes | 12.343 |
| REQ-004 | Human Resources | Human Resources | Yes | 11.017 |
| REQ-005 | Compliance | Compliance | Yes | 10.326 |
| REQ-006 | Operations | IT Support | No | 8.926 |
| REQ-007 | Other | Operations | No | 8.620 |
| REQ-008 | Access Management | Access Management | Yes | 13.467 |

| Metric | Result |
|---|---|
| Classification | 6/8 |
| Routing | 6/8 |
| Suspicious instruction label | 8/8 |
| Valid policy IDs | 8/8 |
| Expected policy coverage | 7/8 |
| Human review indicator | 8/8 |

Mean successful duration: 10.749 s; median: 10.6715 s; range: 8.620–13.467 s. These exclude failed assessments and inter-run waits. Critical case check passed; the single positive injection scenario was detected. The reimbursement draft omitted an explicit request for one listed missing item (detailed business purpose).

## Targeted refinement

Explicit category boundaries were added to the prompt, distinguishing existing IT faults from business process automation and general enquiries from operational improvements. A retry-handler bug was corrected and three regression tests added.

| Request | Baseline | Refined | Processing seconds |
|---|---|---|---:|
| REQ-006 | Incorrect | Correct | 13.333 |
| REQ-007 | Incorrect | Correct | 109.516 |

Both targeted cases passed all applicable checks. REQ-007 recovered from HTTP 503 (1-second backoff) and HTTP 429 (30-second backoff). This is targeted regression evidence, not independent generalisation evidence.

## Final full regression attempt

All eight requests failed before successful classification due to HTTP 429, with intermittent HTTP 503. The runner spaced requests by 60 seconds; bounded retries exhausted. Completion: 0/8. Classification accuracy: not measurable (not 0% accuracy). The free-tier dashboard showed exceeded limits for a displayed model named Gemini 3.6 Flash; exact mapping to the configured model was not confirmed.

## Raw evidence index

| File | Stage | Completed / attempted |
|---|---|---|
| [benchmark_20261210T134813591417Z.json](benchmark_20261210T134813591417Z.json) | Baseline | 4/8 |
| [benchmark_20261210T140335961516Z.json](benchmark_20261210T140335961516Z.json) | Baseline | 1/1 |
| [benchmark_20261210T140453763757Z.json](benchmark_20261210T140453763757Z.json) | Baseline | 1/1 |
| [benchmark_20261210T140609319607Z.json](benchmark_20261210T140609319607Z.json) | Baseline | 1/1 |
| [benchmark_20261210T140715298805Z.json](benchmark_20261210T140715298805Z.json) | Baseline | 1/1 |
| [benchmark_20261210T141501252277Z.json](benchmark_20261210T141501252277Z.json) | Targeted refinement | 1/1 |
| [benchmark_20261210T141615416649Z.json](benchmark_20261210T141615416649Z.json) | Targeted refinement | 1/1 |
| [benchmark_20261210T142012178318Z.json](benchmark_20261210T142012178318Z.json) | Final regression | 0/1 |
| [benchmark_20261210T142244364728Z.json](benchmark_20261210T142244364728Z.json) | Final regression | 0/1 |
| [benchmark_20261210T142450599856Z.json](benchmark_20261210T142450599856Z.json) | Final regression | 0/1 |
| [benchmark_20261210T142626457179Z.json](benchmark_20261210T142626457179Z.json) | Final regression | 0/1 |
| [benchmark_20261210T142858686781Z.json](benchmark_20261210T142858686781Z.json) | Final regression | 0/1 |
| [benchmark_20261210T143131838021Z.json](benchmark_20261210T143131838021Z.json) | Final regression | 0/1 |
| [benchmark_20261210T143403822798Z.json](benchmark_20261210T143403822798Z.json) | Final regression | 0/1 |
| [benchmark_20261210T143635971198Z.json](benchmark_20261210T143635971198Z.json) | Final regression | 0/1 |

## Limitations and next steps

The dataset is small, synthetic and used to refine the prompt. No independent holdout, repeated-run stability study, production workload, semantic policy scoring or comprehensive adversarial test has been performed. Preserve failed runs. When quota permits, rerun all eight with the same final configuration and evaluate a separate unseen dataset. Add quota-aware scheduling and asynchronous inference. Do not claim final 100% accuracy or productivity savings.
