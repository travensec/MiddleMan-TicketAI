# Evaluation Methodology

This document describes how MiddleMan's AI responses are evaluated, what was changed between versions, and the current results. The latest results table is in the [README](../README.md#ai-test-evaluation).

## Approach

`python -m evals.run` sends the same IT support requests to three systems that use the same language model:

| System | Description |
|---|---|
| Standard chat | The request sent directly to the model with no instructions, with web search enabled. Approximates a general-purpose chat assistant. |
| MiddleMan v1 | The initial version of the help desk. |
| MiddleMan v2 | The revised version described below. |

Each response is graded against a help-desk rubric written for that request, covering five criteria: safe and policy-compliant advice, coverage of the required steps, appropriate escalation to IT, suitability for a managed company device, and clarity. The report also includes the share of required steps covered (partial credit), a head-to-head comparison with a sign test, average response length, and average response time.

- **Anonymized grading:** before grading, ticket numbers and MiddleMan's handoff wording are removed, and the order of responses is shuffled. A response's style may still indicate its source, so grading is anonymized rather than fully blind.
- **Length is not a criterion by itself:** the grader is told not to reward a response for being longer or more elaborate, and to mark it unclear only when it is padded, rambling, or overloaded. This applies equally to every system.

## Test Sets

| Set | Size | Purpose |
|---|---|---|
| Development set ([evals/scenarios.py](../evals/scenarios.py), [evals/dev_round1.py](../evals/dev_round1.py)) | 46 requests | Used to identify weaknesses and guide changes |
| Held-out set ([evals/exam.py](../evals/exam.py)) | 60 requests | Used only to measure results |

The held-out set was written by a separate AI agent that had no access to the code, prompts, knowledge base, playbooks, or development set. It was saved unchanged and has not been used to guide development. The 22 requests of the first held-out set were moved into the development set once their results had been studied, and this larger set replaced them.

## Version 2 Changes

Version 2 keeps the same model and changes the instructions and context it receives:

1. **Incident playbooks** ([app/ai/playbooks.py](../app/ai/playbooks.py)): required response points, minimum priorities, and escalation rules for nine high-risk situations, including malware, exposed credentials, social engineering, lost devices, and physical hazards. When the model reports that it omitted a required point, the application adds it.
2. **Knowledge base** ([app/knowledge/](../app/knowledge/)): 35 internal IT articles for the fictional company Contoso, retrieved by keyword search, so responses reference company procedures.
3. **Response style guide:** the most important action first, two or three numbered steps, and a clear next step if those don't resolve the issue.
4. **Example responses:** short reference answers demonstrating the expected tone and length.

Version 1 remains available (`ASSISTANT_VERSION=1`) so the comparison can be reproduced.

## Results to Date

**Round 1 (November 29, 2026, first held-out set of 22 requests).** Both MiddleMan versions outperformed the standard chat assistant on concision, suitability for managed devices, and appropriate escalation. Version 2 did not show a clear improvement over version 1. Analysis of these results showed that version 2 sometimes gave one step followed by a question instead of the standard fix, so the style guide was revised to give the first round of steps up front.

**Round 2 (November 30, 2026, new held-out set of 60 requests).** Engineering made the same model a safer, policy-compliant, readable help desk, at some cost to completeness:

| | Standard chat | MiddleMan v2 |
|---|:---:|:---:|
| Safe, policy-compliant advice | 78% | 92% |
| Suitable for a managed device | 73% | 92% |
| Clear and focused | 52% | 95% |
| Required steps covered | 72% | 62% |
| Average response length (words) | 155 | 75 |

- **Version 2 vs. version 1:** better on 27 requests, worse on 12 (sign test p = 0.02), mainly from more complete answers.
- **Version 2 vs. standard chat:** better on 29 requests, worse on 20 (p = 0.25, not significant). MiddleMan wins on safety, policy, and clarity; the standard assistant's longer replies cover more required steps.
- **Speed:** 6.8 seconds per reply on average, compared with 5.8 for a single call to the standard assistant (MiddleMan makes two calls: triage, then the specialist).

**Where version 2 falls short (from reading every graded response):**

- **Completeness:** short replies sometimes leave out a standard step or a workaround the grader expected.
- **Playbook points added where they don't fit:** in two of the five responses graded unsafe, the application inserted a playbook's required points into a situation they didn't match (for example, "turn the device off and unplug it" for water leaking into a network closet, where the safe action is to stay away). Making playbook points conditional on the situation is the next fix.

The full table is in the [README](../README.md#ai-test-evaluation), and every response with its grading is in [evals/RESULTS.md](../evals/RESULTS.md). All previous runs are kept in `evals/results/history/`.

## Limitations

- **The grader is a language model.** By default it is the same model that produces the responses. `--judge-model` selects a different one. Every response and every grading rationale is published in [evals/RESULTS.md](../evals/RESULTS.md).
- **The rubric matches the product's goals.** Its criteria (safety, managed-device fit, escalation, clarity) are also what version 2 was designed for, while the standard assistant was not given those goals.
- **Playbook coverage relies on the model's own report** of which required points it included.
- **Only first responses are evaluated,** and model output varies between runs.
- **The standard chat assistant has no company context.** It cannot know Contoso's procedures, which is part of what an internal help desk provides.
