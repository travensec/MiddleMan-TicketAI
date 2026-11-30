<div align="center">

# MiddleMan · TicketAI

**An AI-assisted IT help desk with a technician ticketing portal.**

[![CI](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml/badge.svg)](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)
![OpenAI](https://img.shields.io/badge/OpenAI_API-412991?logo=openai&logoColor=white)

[Overview](#overview) · [Features](#features) · [Architecture](#architecture) · [Evaluation](#ai-test-evaluation) · [Getting Started](#getting-started)

![Demo of an employee reporting a VPN issue, the AI responding, and a technician claiming the ticket and replying](docs/demo.gif)

</div>

## Overview

MiddleMan is an IT support platform built as a demo project. Employees describe a technical problem in a chat, and AI agents classify the request and suggest troubleshooting steps. Issues that need a person are escalated to a technician portal together with the conversation, the device/error details, and the AI's own diagnosis/

## Features

**Employee portal**

- Chat-based support triaged to a networking, software, hardware, or security specialist AI agent
- Escalation to a technician at any time, with in-depth details forwarded to the ticket
- Technician replies delivered in the same conversation box

**Technician portal**

- Ticket dashboard with priority levels, wait times, filters, and ticket claiming
- Ticket view with the conversation, device and error details, AI diagnosis, and a troubleshooting checklist
- Internal notes, resolution tracking, and an archive of closed tickets

| Employee chat | Technician dashboard |
|:---:|:---:|
| ![Employee chat](docs/images/employee-chat.png) | ![Technician dashboard](docs/images/technician-dashboard.png) |
| **Ticket view**  |
| ![Ticket view](docs/images/ticket-detail.png) | 
## Architecture

```mermaid
flowchart LR
    E[Employee message] --> T[Triage agent]
    T --> S[Specialist agent]
    K[(Knowledge base)] --> S
    S --> R{Application rules}
    R -->|Resolved| D[Employee confirms fix]
    R -->|Escalated| Q[Technician dashboard]
    Q --> H[Technician replies in the chat]
```

The language model returns structured recommendations: a category, a priority, a response, and troubleshooting steps. Final decisions on priority, escalation, and ticket status are made by application rules, which also apply incident playbooks for specific reoccuring/important situations such as potential malware or a broken hardware.

## Technical Overview

| Area | Implementation |
|---|---|
| AI workflow | LangGraph workflow with a triage agent and four specialist agents, using the OpenAI Responses API with structured output |
| Knowledge base | Internal IT articles retrieved by keyword search and provided to the specialist agents |
| Backend | Python, FastAPI, SQLite |
| Frontend | HTML, CSS, and JavaScript |

## AI Test-Evaluation

MiddleMan was compared with a standard chat assistant using the same model, on IT support requests that were not used during development (to prevent benchmark bias).

<!-- benchmark:start -->
All systems use the same language model (`gpt-6-luna`). Responses were anonymized, shuffled, and graded by a separate model run (`gpt-6-luna`), 3 times per request with the majority result recorded against a help-desk rubric. Evaluated 2026-11-30.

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

Head-to-head: each request is scored on the five criteria plus the share of required steps covered; equal scores are left out. Sign test (each comparison on its own, no correction for multiple comparisons): Standard chat p = 0.006, MiddleMan v1 p = 0.04. 1 of 60 requests were judged a tie.

Methodology: [docs/AI_QUALITY.md](docs/AI_QUALITY.md) · Full results and every response: [evals/RESULTS.md](evals/RESULTS.md)
<!-- benchmark:end -->

**Summary:** engineering made the same model a safer, policy-compliant, readable help desk, at some cost to completeness. Compared with a standard chat assistant, MiddleMan v2 gave safe advice more often (92% vs. 78%), stayed within what a managed company laptop allows (92% vs. 73%), and was clear and focused far more often (95% vs. 52%) at half the length. The standard assistant's longer replies covered more of the required steps (72% vs. 62%). Version 2 is a statistically significant improvement over version 1 (p = 0.02); against the standard assistant the overall result is mixed (p = 0.25). Closing the completeness gap is the current focus, documented in the [methodology](docs/AI_QUALITY.md).

## Getting Started

Requires [Python 3.12+](https://www.python.org/downloads/).

```bash
git clone https://github.com/travensec/MiddleMan-TicketAI.git
cd MiddleMan-TicketAI
python run.py
```

The first run installs dependencies and opens the employee chat in your browser. The technician portal is available at `http://127.0.0.1:8000/tickets`, and sample tickets are included.

| Option | Instructions |
|---|---|
| Docker | Run `docker compose up --build`, then open `http://localhost:8000` |
| OpenAI API | Copy `.env.example` to `.env` and add an API key and model. Without a key, the app uses labeled simulated responses. |
| Windows | If `python` opens the Microsoft Store, use `py run.py` |

## Development

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium

python -m pytest                # unit, API, and browser tests
ruff check .                    # linting
python -m evals.run             # AI evaluation (requires an API key)
python scripts/record_demo.py   # regenerate the demo GIF and screenshots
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
