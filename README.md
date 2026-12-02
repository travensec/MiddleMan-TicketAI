<div align="center">

# MiddleMan · TicketAI

**An AI-assisted IT help desk with a technician ticketing portal.**

[![CI](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml/badge.svg)](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)
![OpenAI](https://img.shields.io/badge/OpenAI_API-412991?logo=openai&logoColor=white)

[Overview](#overview) · [Features](#features) · [Architecture](#architecture) · [Evaluation](#ai-test-evaluation) · [Getting Started](#getting-started)

![Demo of a user reporting a VPN issue, the AI responding, and a technician claiming the ticket and replying](docs/demo.gif)

</div>

## Overview

MiddleMan is an AI-powered IT help desk. Anyone with a tech problem describes it in a chat, and a team of AI agents works out what kind of issue it is, sends it to the right specialist (networking, software, hardware, or security), and walks the person through a fix in plain language. When an issue needs a human, such as a security incident or broken hardware, the ticket is escalated to a technician portal with the full conversation, device details, and the AI's diagnosis already attached, so the technician can pick it up without starting over.

## Features

**Support chat**

- Chat-based support triaged to a networking, software, hardware, or security specialist AI agent
- Escalation to a technician at any time, with in-depth details forwarded to the ticket
- Technician replies delivered in the same conversation box

**Technician portal**

- Ticket dashboard with priority levels, wait times, filters, and ticket claiming
- Ticket view with the conversation, device and error details, AI diagnosis, and a troubleshooting checklist
- Internal notes, resolution tracking, and an archive of closed tickets

| Support chat | Technician dashboard |
|:---:|:---:|
| ![Support chat](docs/images/support-chat.png) | ![Technician dashboard](docs/images/technician-dashboard.png) |
| **Ticket view** | **Mobile layout** |
| ![Ticket view](docs/images/ticket-detail.png) | ![Mobile layout](docs/images/mobile.png) |

## Architecture

```mermaid
flowchart LR
    E[User message] --> T[Triage agent]
    T --> S[Specialist agent]
    K[(Knowledge base)] --> S
    S --> R{Application rules}
    R -->|Resolved| D[User confirms the fix]
    R -->|Escalated| Q[Technician dashboard]
    Q --> H[Technician replies in the chat]
```

The language model returns structured recommendations: a category, a priority, a response, and troubleshooting steps. Final decisions on priority, escalation, and ticket status are made by application rules, which also apply incident playbooks for high-risk situations such as malware or damaged hardware.

## Technical Overview

| Area | Implementation |
|---|---|
| AI workflow | LangGraph workflow with a triage agent and four specialist agents, using the OpenAI Responses API with structured output |
| Knowledge base | Internal IT articles retrieved by keyword search and provided to the specialist agents |
| Backend | Python, FastAPI, SQLite |
| Frontend | HTML, CSS, and JavaScript |

## AI Test-Evaluation

MiddleMan was tested against a standard chat assistant on 60 IT requests that were never used during development.

<!-- benchmark:start -->
Every system uses the same model (`gpt-6-luna`). Replies were anonymized and graded blind by a separate model run, 3 times each. Evaluated 2026-11-30.

**Held-out test set (60 requests, not used during development)**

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

_Sign test on the head-to-head row: vs. Standard chat p = 0.006, vs. MiddleMan v1 p = 0.04._
<!-- benchmark:end -->

**In short:** MiddleMan v2 scored better than the standard assistant on 34 of 60 requests and worse on 14, with safer, more policy-compliant, and clearer answers at half the length, while covering slightly fewer required steps. [Methodology](docs/AI_QUALITY.md) · [Full results](evals/RESULTS.md)

## Getting Started

**Without an OpenAI API key, the app cannot connect to a real AI and uses simulated, rule-based replies, so you can still explore every feature. The results in [AI Test-Evaluation](#ai-test-evaluation) were produced with a real OpenAI API key using the `gpt-6-luna` model.**

Requires [Python 3.12+](https://www.python.org/downloads/).

```bash
git clone https://github.com/travensec/MiddleMan-TicketAI.git
cd MiddleMan-TicketAI
python run.py
```

The first run installs dependencies and opens the support chat in your browser. The technician portal is available at `http://127.0.0.1:8000/tickets`, and sample tickets are included.

| Option | Instructions |
|---|---|
| Docker | Run `docker compose up --build`, then open `http://localhost:8000` |
| OpenAI API | Copy `.env.example` to `.env` and add an API key and model. Without a key, the app uses labeled simulated responses. |
| Windows | If `python` opens the Microsoft Store, use `py run.py` |

## Development

Commands to run the test suite and the AI evaluation yourself:

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium

python -m pytest                # unit, API, and browser tests
ruff check .                    # linting
python -m evals.run             # AI evaluation (requires an API key)
```

## Project Structure

| Folder | Contents |
|---|---|
| `app/` | Backend, AI agents, knowledge base, and web interface |
| `tests/` | Unit, API, and browser tests |
| `evals/` | Evaluation scenarios, grading, and results |
| `docs/` | [Technical documentation](docs/TECHNICAL.md) and [evaluation methodology](docs/AI_QUALITY.md) |
| `scripts/` | Demo recording and API key check |

---

<div align="center">
<sub>Portfolio project by <a href="https://github.com/travensec">travensec</a>. All people, companies, and data are fictional. The technician portal has no login so visitors can explore both portals.</sub>
</div>
