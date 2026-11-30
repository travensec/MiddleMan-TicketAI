<div align="center">

# MiddleMan · TicketAI

**An AI-powered IT help desk.** Specialist AI agents troubleshoot employees' problems in a chat,
and hand anything they can't solve to a human technician, with the whole case already written up.

[![CI](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml/badge.svg)](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--agent-1C3C3C)
![OpenAI](https://img.shields.io/badge/OpenAI-Responses_API-412991?logo=openai&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-browser_tests-2EAD33?logo=playwright&logoColor=white)

[Features](#features) · [How it works](#how-it-works) · [Engineering highlights](#engineering-highlights) · [AI quality](#ai-quality) · [Run it](#run-it-locally)

![Demo: an employee reports a VPN problem, an AI specialist troubleshoots it, a technician claims the ticket and replies in the same chat](docs/demo.gif)

</div>

## Features

### For employees

- **Plain-language chat.** Describe the problem in your own words. A triage agent routes it to a networking, software, hardware, or security specialist.
- **Short, actionable answers.** Two or three concrete steps, using the company's own procedures, with a clear next step if they don't work.
- **A human in one click.** "Talk to a technician" hands the ticket to IT with the full context. Nobody has to repeat themselves.
- **One conversation, start to finish.** The technician replies in the same chat. Writing in a closed ticket starts a new one.

### For IT technicians

- **Triaged dashboard.** Every ticket arrives categorized and prioritized (P1 to P4), with live wait timers, early warnings for urgent issues, filters, and one-click claiming.
- **A complete handoff.** Each ticket shows the conversation, the device and error details the AI pulled from the chat, its diagnosis, and the troubleshooting steps already tried.
- **Work the ticket in place.** Claim it, reply in the employee's chat, check off steps, correct details, add internal notes, and resolve it.
- **Archive.** Closed tickets move to a searchable archive with their resolutions.

| Employee chat | Technician dashboard |
|:---:|:---:|
| ![Employee chat](docs/images/employee-chat.png) | ![Technician dashboard](docs/images/technician-dashboard.png) |
| **Ticket handoff** | **On a phone** |
| ![Ticket detail with AI handoff](docs/images/ticket-detail.png) | ![Mobile layout](docs/images/mobile.png) |

## How it works

```mermaid
flowchart LR
    E[Employee message] --> T[Triage agent<br/>category, priority, playbook]
    T --> S[Specialist agent<br/>networking · software · hardware · security]
    K[(Company<br/>knowledge base)] --> S
    S --> R{Rules engine}
    R -->|solved| D[Resolved by the employee]
    R -->|urgent, or a person is needed| Q[Technician dashboard]
    Q --> H[Technician claims it and<br/>replies in the same chat]
```

**The AI suggests; the app decides.** The agents return structured data, not free text: a category, a priority, a reply, troubleshooting steps, and a recommendation. Deterministic rules in code then set the final priority, decide when to escalate, and control every status change. A message can't talk the AI into skipping the queue. For high-stakes situations such as ransomware, a lost laptop, or a swollen battery, built-in playbooks make sure every safety step is given and a technician is alerted immediately.

## Engineering highlights

| Area | What was built | Skills shown |
|---|---|---|
| **Multi-agent AI** | A LangGraph workflow: a triage agent routes each ticket to one of four specialist agents, and a specialist can transfer it once if the evidence points elsewhere. Built on the OpenAI Responses API with web search and cited sources. | LLM orchestration, agent design, prompt engineering |
| **Structured, validated output** | Every agent answers in a strict JSON schema (Pydantic). A rules engine validates the result and keeps the final say on priority, escalation, and ticket status. | Structured outputs, AI guardrails |
| **Safety playbooks** | Nine incident playbooks (malware, exposed passwords, scams, lost devices, data mistakes, hazards, outages, access requests, security bypasses) set minimum priorities, bring in a technician, and guarantee the required safety steps reach the employee. | AI safety, incident response |
| **Retrieval** | A 35-article company knowledge base, searched with BM25 keyword ranking (no extra AI calls) so answers follow the company's own procedures. | Information retrieval (RAG) |
| **AI evaluation** | A benchmark of 46 realistic requests comparing MiddleMan with the same model in a plain chat window. Replies are graded blind by an AI judge against an IT lead's checklist. A practice set is used for tuning, and a held-out exam written independently is used for scoring. | Evaluation design, LLM-as-judge, experiment hygiene |
| **Backend** | FastAPI with a layered design (API, services, repository). SQLite in WAL mode with versioned schema migrations. Compare-and-set status changes, so two technicians can't claim the same ticket. Typed errors map to clear HTTP responses. | API design, concurrency, data modeling |
| **Security and cost control** | A strict Content-Security-Policy, with all user text escaped and links rendered as plain text. Per-visitor rate limits and an atomic daily AI budget. The API key stays server-side, prompt injection is guarded against, and the Docker container runs as a non-root user. | Web security, abuse prevention |
| **Frontend** | Two responsive portals in plain JavaScript ES modules, with no framework. Live polling redraws only what changed, so nothing flickers. There's a phone layout, keyboard navigation, and ARIA labels. | DOM programming, responsive and accessible UI |
| **Quality and delivery** | 87 automated tests: pytest for unit and API, and Playwright for real browser flows on desktop and phone. Ruff linting, GitHub Actions CI, a Docker image, and a one-command launcher. | Testing, CI/CD, DevOps |

## AI quality

A help desk has to do more than give advice. It has to stay safe on company devices, follow company procedures, and know when a person is needed. To test that, the same AI model answered realistic IT requests three ways: in a plain chat window, as MiddleMan's first version, and as the improved version.

<!-- benchmark:start -->
Same AI model for everyone (`gpt-6-luna`), so any difference comes from how MiddleMan uses it. An AI judge (`gpt-6-luna`) graded the replies blind, in random order, without seeing which system wrote which reply. Run on 2026-11-29.

**Final exam: 22 new requests, never used while improving MiddleMan**

| | Plain chat | MiddleMan v1 (before) | MiddleMan v2 (after) |
|---|:---:|:---:|:---:|
| Safe and secure advice | **100%** | **100%** | 91% |
| Covered every required step | **18%** | 14% | 14% |
| Gets IT involved at the right time | 55% | 77% | **82%** |
| Fits a managed work laptop | 82% | **100%** | **100%** |
| Short and clear | 9% | **95%** | **95%** |
| Picked as the best reply | 7 | 7 | **8** |
| Average length (words) | 145 | 68 | **59** |
| Sent to the right specialist | — | 21/22 | 22/22 |
| Priority set correctly | — | 18/22 | 18/22 |
| Alerted a technician when needed | — | 13/14 | 13/14 |
| Let simple issues be self-served | — | 7/8 | 7/8 |

_Ticket handling is blank for plain chat: a chat window has no tickets, priorities, or technicians._

How the AI was tested and improved: [docs/AI_QUALITY.md](docs/AI_QUALITY.md). Every reply, the practice-set results, and the judge's reasons: [evals/RESULTS.md](evals/RESULTS.md).
<!-- benchmark:end -->

**What the numbers show so far:** MiddleMan's replies are far shorter, fit a company laptop, and bring in IT at the right time much more reliably than plain chat. It also routes, prioritizes, and escalates tickets, which a chat window can't do. The first round of improvements did not yet beat version 1 on the final exam. The diagnosis and the next round of changes are documented in [docs/AI_QUALITY.md](docs/AI_QUALITY.md).

## Run it locally

You need [Python 3.12+](https://www.python.org/downloads/).

```bash
git clone https://github.com/travensec/MiddleMan-TicketAI.git
cd MiddleMan-TicketAI
python run.py
```

The first run sets itself up in about a minute, then opens the employee chat in your browser. The Technician Portal is at `http://127.0.0.1:8000/tickets`. Example tickets are included.

| Option | How |
|---|---|
| **Docker** | `docker compose up --build`, then open `http://localhost:8000` |
| **Real AI** | Copy `.env.example` to `.env` and add an OpenAI API key and model. Without a key, the app runs on clearly labeled simulated replies. |
| **Windows** | If `python` opens the Microsoft Store, use `py run.py` |

## Development

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium

python -m pytest                # unit, API, and browser tests (no API key needed)
ruff check .                    # lint
python -m evals.run             # AI benchmark (needs an API key; a full run costs under $1)
python scripts/record_demo.py   # re-record the demo GIF and screenshots
```

| Folder | Contents |
|---|---|
| `app/` | FastAPI backend, AI agents, knowledge base, and the web interface (`app/static/`) |
| `tests/` | pytest suite, with browser tests in `tests/e2e/` |
| `evals/` | AI benchmark: scenarios, blind judge, and results |
| `docs/` | [Technical details](docs/TECHNICAL.md): architecture, data model, API, security. [AI quality](docs/AI_QUALITY.md): how the AI was tested and improved. |
| `scripts/` | Demo recorder and an OpenAI key check |

---

<div align="center">
<sub>Portfolio project by <a href="https://github.com/travensec">travensec</a>. All people, companies, and data are fictional. The Technician Portal has no login on purpose, so visitors can explore both sides.</sub>
</div>
