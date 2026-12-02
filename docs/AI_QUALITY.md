# AI Evaluation

How MiddleMan's answers were tested and improved. The results table is in the [README](../README.md#ai-test-evaluation).

## How It Was Tested

The same IT requests were sent to three systems that use the same AI model:

- **Standard chat:** the request sent straight to the model, with no instructions. This is like asking a general chatbot.
- **MiddleMan v1:** the first version of the help desk.
- **MiddleMan v2:** the improved version.

A separate AI grader compared the anonymized, shuffled replies against an IT lead's checklist for each request. It graded five things: safe advice, required steps covered, escalating to IT when needed, staying within what a company laptop allows, and clarity. Each request was graded three times, and the majority result counts.

There are two sets of requests:

- **Development set (46 requests):** used to find weaknesses and improve the bot.
- **Held-out set (60 requests):** written by a separate AI agent that never saw the code, and used only to measure the final result.

## What Changed in Version 2

- **Incident playbooks:** required steps for nine high-risk situations, such as malware, phishing, lost devices, and physical hazards.
- **Knowledge base:** 35 internal IT articles for a fictional company, so answers point to the right company procedures.
- **Style guide and examples:** the standard fixes up front in plain language, a workaround if the person can't work, and a clear next step.
- **Speed:** less model "thinking" per reply and at most one web search.

## How It Improved

| Round | Result |
|---|---|
| 1 | v2 was safer and clearer than standard chat, but no better than v1. |
| 2 | v2 beat standard chat on safety and clarity, but missed more required steps, and the overall win was not significant. Two playbook rules were also being applied where they didn't fit. |
| 3 (final) | After fixing those issues, v2 scored better than standard chat on 34 of 60 requests and worse on 14 (p = 0.006), and better than v1 (p = 0.04). |

Every figure in the final run was recomputed by a separate script, which found no errors and no overlap between the two test sets.

## Limitations

- The grader is also an AI model, so treat the results as strong evidence rather than proof.
- Only the first reply to each request is tested.
- Standard chat still covers slightly more required steps, because its answers are about twice as long.
- One known error remains: a report about a former employee's active account received the "change your own password" steps.

Full tables for both sets are in [evals/RESULTS.md](../evals/RESULTS.md), and every reply and grade is in [evals/results/latest.json](../evals/results/latest.json).
