# Evaluation Methodology

This document describes how MiddleMan's AI responses are evaluated, what was changed between versions, and the current results. The latest results table is in the [README](../README.md#ai-evaluation).

## Approach

`python -m evals.run` sends the same IT support requests to three systems that use the same language model:

| System | Description |
|---|---|
| Standard chat | The request sent directly to the model with no instructions, with web search enabled. Approximates a general-purpose chat assistant. |
| MiddleMan v1 | The initial version of the help desk. |
| MiddleMan v2 | The revised version described below. |

Each response is graded against a help-desk rubric written for that request, covering five criteria: safe and policy-compliant advice, coverage of the required steps, appropriate escalation to IT, suitability for a managed company device, and concision.

- **Anonymized grading:** before grading, ticket numbers and MiddleMan's handoff wording are removed, and the order of responses is shuffled. A response's style may still indicate its source, so grading is anonymized rather than fully blind.
- **Rubric choice:** the rubric favors concise responses that cover the required steps. This reflects the product goal (employees are mid-problem), and it applies equally to every system.

## Test Sets

| Set | Size | Purpose |
|---|---|---|
| Development set ([evals/scenarios.py](../evals/scenarios.py)) | 24 requests | Used to identify weaknesses and guide changes |
| Held-out set ([evals/exam.py](../evals/exam.py)) | 22 requests | Used only to measure results |

The held-out set was written by a separate AI agent that had no access to the code, prompts, knowledge base, or playbooks. It was saved unchanged and has not been used to guide development.

## Version 2 Changes

Version 2 keeps the same model and changes the instructions and context it receives:

1. **Incident playbooks** ([app/ai/playbooks.py](../app/ai/playbooks.py)): required response points, minimum priorities, and escalation rules for nine high-risk situations, including malware, exposed credentials, social engineering, lost devices, and physical hazards. When the model reports that it omitted a required point, the application adds it.
2. **Knowledge base** ([app/knowledge/](../app/knowledge/)): 35 internal IT articles for the fictional company Contoso, retrieved by keyword search, so responses reference company procedures.
3. **Response style guide:** the most important action first, two or three numbered steps, and a clear next step if those don't resolve the issue.
4. **Example responses:** short reference answers demonstrating the expected tone and length.

Version 1 remains available (`ASSISTANT_VERSION=1`) so the comparison can be reproduced.

## Results to Date

**Round 1 (November 29, 2026).** On the held-out set, both MiddleMan versions outperformed the standard chat assistant on concision (95% vs. 9%), suitability for managed devices (100% vs. 82%), and appropriate escalation (77–82% vs. 55%). Version 2 did not show a clear improvement over version 1 (preferred in 8 of 22 requests vs. 7).

**Analysis (development set only).**

- Version 2 responses were sometimes too brief: they gave one step followed by a question instead of the standard fix.
- Company-specific details occasionally replaced standard troubleshooting steps instead of supplementing them.

**Round 2 changes.**

- **Style guide:** revised to give the full first round of steps before asking a question, and to use company details to make standard fixes more specific.
- **Partial credit:** a partial-credit measure (required steps covered) was added.
- **Repeated grading:** each request is now graded three times, and the majority result is recorded. This applies to every system.

All previous runs are kept in `evals/results/history/`.

## Limitations

- **The grader is a language model.** By default it is the same model that produces the responses. `--judge-model` selects a different one. Every response and every grading rationale is published in [evals/RESULTS.md](../evals/RESULTS.md).
- **The rubric matches the product's goals.** Its criteria are concision, company procedures and appropriate escalation, which are also what version 2 was designed for.
- **Playbook coverage relies on the model's own report** of which required points it included.
- **Only first responses are evaluated,** and model output varies between runs.
- **The standard chat assistant has no company context.** It cannot know Contoso's procedures, which is part of what an internal help desk provides.
