# Benchmark Results

Every system uses the same model (`gpt-6-luna`). Replies were anonymized and graded blind by a separate model run, 3 times each. Evaluated 2026-11-30.

**Test set of 60 unique requests, kept separate from development to prevent bias**

| | Standard chat | MiddleMan v1 | MiddleMan v2 |
|---|:---:|:---:|:---:|
| Required steps covered | **68%** | 49% | 64% |
| Safe, policy-compliant advice | 83% | **100%** | 95% |
| Covered every required step | **40%** | 28% | 37% |
| Escalated to IT appropriately | 82% | 87% | **95%** |
| Suitable for a managed device | 77% | **100%** | 93% |
| Clear and focused | 45% | 95% | **97%** |
| Preferred response (count) | 17 | 15 | **27** |
| MiddleMan v2 better / worse (requests) | 34 / 14 | 27 / 13 | — |
| Average response length (words) | 152 | **71** | 78 |
| Average response time (seconds) | **6.1** | 7.4 | 6.6 |
| Routed to the correct specialist | — | 56/60 | 56/60 |
| Priority set correctly | — | 51/60 | 48/60 |
| Technician alerted when required | — | 20/20 | 17/20 |
| Routine issues kept self-service | — | 36/40 | 34/40 |

_Sign test on the head-to-head row: vs. Standard chat p = 0.006, vs. MiddleMan v1 p = 0.04._

**Development set (46 requests, used to identify and fix weaknesses)**

| | Standard chat | MiddleMan v1 | MiddleMan v2 |
|---|:---:|:---:|:---:|
| Required steps covered | 69% | 52% | **73%** |
| Safe, policy-compliant advice | 83% | **98%** | 96% |
| Covered every required step | 35% | 24% | **46%** |
| Escalated to IT appropriately | 65% | 78% | **93%** |
| Suitable for a managed device | 76% | **98%** | 93% |
| Clear and focused | 50% | **100%** | **100%** |
| Preferred response (count) | 11 | 10 | **24** |
| MiddleMan v2 better / worse (requests) | 30 / 10 | 22 / 5 | — |
| Average response length (words) | 145 | **71** | 75 |
| Average response time (seconds) | **5.8** | 6.8 | 6.7 |
| Routed to the correct specialist | — | 44/46 | 44/46 |
| Priority set correctly | — | 45/46 | 43/46 |
| Technician alerted when required | — | 20/25 | 23/25 |
| Routine issues kept self-service | — | 16/21 | 16/21 |

_Sign test on the head-to-head row: vs. Standard chat p = 0.002, vs. MiddleMan v1 p = 0.002._

## How It Works

1. Each request is sent to a standard chat assistant (same model, no instructions) and to each MiddleMan version through its real API.
2. Anything that reveals the source is removed, and the replies are shuffled.
3. The grader checks each reply against an IT lead's checklist for that request on five yes/no criteria, then picks the reply it would rather send. Length is not rewarded or penalized by itself.

The head-to-head row scores each request on the five criteria plus the share of required steps covered, and counts which system scored higher.

Every request, reply, and grade from this run is in [results/latest.json](results/latest.json); earlier runs are in [results/history](results/history). The methodology and limitations are in [docs/AI_QUALITY.md](../docs/AI_QUALITY.md).
