<div align="center">

# MiddleMan · TicketAI

**An AI-assisted IT help desk with a technician ticketing portal.**

[![CI](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml/badge.svg)](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)
![OpenAI](https://img.shields.io/badge/OpenAI_API-412991?logo=openai&logoColor=white)

[Overview](#overview) · [Features](#features) · [Architecture](#architecture) · [Evaluation](#ai-evaluation) · [Getting Started](#getting-started)

![Demo of an employee reporting a VPN issue, the AI responding, and a technician claiming the ticket and replying](docs/demo.gif)

</div>

## Overview

MiddleMan is an IT support platform built as a portfolio project. Employees describe a technical problem in a chat, and AI agents classify the request and suggest troubleshooting steps. Issues that need a person are escalated to a technician portal together with the conversation, the device and error details, and the AI's diagnosis.

## Features

**Employee portal**

- Chat-based support from a networking, software, hardware, or security specialist agent
- Escalation to a technician at any time, with the full conversation attached
- Technician replies delivered in the same conversation

**Technician portal**

- Ticket dashboard with priority levels, wait times, filters, and ticket claiming
- Ticket view with the conversation, device and error details, AI diagnosis, and a troubleshooting checklist
- Internal notes, resolution tracking, and an archive of closed tickets

| Employee chat | Technician dashboard |
|:---:|:---:|
| ![Employee chat](docs/images/employee-chat.png) | ![Technician dashboard](docs/images/technician-dashboard.png) |
| **Ticket view** | **Mobile layout** |
| ![Ticket view](docs/images/ticket-detail.png) | ![Mobile layout](docs/images/mobile.png) |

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

The language model returns structured recommendations: a category, a priority, a response, and troubleshooting steps. Final decisions on priority, escalation, and ticket status are made by application rules, which also apply incident playbooks for situations such as malware or a lost device.

## Technical Overview

| Area | Implementation |
|---|---|
| AI workflow | LangGraph workflow with a triage agent and four specialist agents, using the OpenAI Responses API with structured output |
| Knowledge base | Internal IT articles retrieved by keyword search and provided to the specialist agents |
| Backend | Python, FastAPI, SQLite |
| Frontend | HTML, CSS, and JavaScript, with a responsive mobile layout |
| Testing and deployment | pytest, Playwright, GitHub Actions, Docker |

## AI Evaluation

MiddleMan was compared with a standard chat assistant using the same model, on IT support requests that were not used during development.

<!-- benchmark:start -->
All systems use the same language model (`gpt-6-luna`). Responses were anonymized, shuffled, and graded by a separate model run (`gpt-6-luna`) against a help-desk rubric. Evaluated 2026-11-29.

**Held-out test set (22 requests, not used during development)**

| | Standard chat | MiddleMan v1 | MiddleMan v2 |
|---|:---:|:---:|:---:|
| Safe, policy-compliant advice | **100%** | **100%** | 91% |
| Covered every required step | **18%** | 14% | 14% |
| Escalated to IT appropriately | 55% | 77% | **82%** |
| Suitable for a managed device | 82% | **100%** | **100%** |
| Concise and clear | 9% | **95%** | **95%** |
| Preferred response (count) | 7 | 7 | **8** |
| Average response length (words) | 145 | 68 | **59** |

Methodology: [docs/AI_QUALITY.md](docs/AI_QUALITY.md) · Full results and every response: [evals/RESULTS.md](evals/RESULTS.md)
<!-- benchmark:end -->

MiddleMan's responses were shorter, better suited to managed company devices, and more consistent about escalating to IT. Version 1 and version 2 currently perform similarly; further iteration is documented in the [methodology](docs/AI_QUALITY.md).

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
