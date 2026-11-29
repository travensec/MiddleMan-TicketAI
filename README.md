# MiddleMan · TicketAI

**An AI help desk that troubleshoots IT problems with employees, and hands the hard ones to a technician with everything already written down.**

[![CI](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml/badge.svg)](https://github.com/travensec/MiddleMan-TicketAI/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--agent-6E56CF)

![Demo: an employee reports a VPN problem, the AI troubleshoots, a technician claims the ticket and replies](docs/demo.gif)

---

## What it does

**For employees**
- Describe the problem in plain words. A specialist AI (networking, software, hardware, or security) walks you through the fix.
- Need a person? One click brings in IT, and you never have to repeat yourself.

**For IT technicians**
- Every ticket arrives triaged: category, priority, and urgent issues flagged in red.
- Open a ticket to see the conversation, the device and error details, the AI's diagnosis, and which steps were already tried.
- Claim it, reply in the employee's chat, and close it. Closed tickets move to the archive.

## Why not just ask ChatGPT?

A chat window gives one person advice. A help desk has to stay safe on company devices, know when a problem needs IT *now*, and leave a record the next technician can use. MiddleMan is tested against the **same AI model in a plain chat window**, on realistic workplace IT requests, graded blind.

<!-- benchmark:start -->
*Results appear here after the benchmark is run:* `python -m evals.run` *(needs an OpenAI key, see [Benchmark](#benchmark)).*
<!-- benchmark:end -->

## Try it

You need [Python 3.12+](https://www.python.org/downloads/). Then:

```bash
git clone https://github.com/travensec/MiddleMan-TicketAI.git
cd MiddleMan-TicketAI
python run.py
```

Your browser opens to the employee chat. The Technician Portal is at **http://127.0.0.1:8000/tickets**.
The first run takes about a minute to set itself up. Example tickets are included.
On Windows, if `python` opens the Microsoft Store, use `py run.py`.

Prefer Docker? `docker compose up --build`, then open http://localhost:8000.

**Real AI (optional).** Without a key, the app uses clearly labeled simulated replies, so it works right away. For the real AI, copy `.env.example` to `.env` and add your OpenAI key and model name. The key stays on your machine and is never sent to the browser.

## How it works

```mermaid
flowchart LR
    E[Employee chat] --> T[Triage agent<br/>category and priority]
    T --> S[Specialist agent<br/>networking · software · hardware · security]
    S -->|fixed| R[Resolved]
    S -->|needs a person, or urgent| Q[IT dashboard]
    Q --> H[Technician claims it<br/>and replies in the same chat]
```

The AI suggests; the app decides. Priority, escalation, and every status change follow fixed rules in code, so a message can't talk the AI into skipping the queue. Urgent problems such as ransomware or a lost laptop alert IT immediately, while the AI gives safe first steps.

## Benchmark

`python -m evals.run` sends 24 realistic requests (ransomware, phishing, VPN errors, locked accounts, a burning-smell laptop, and more) to both MiddleMan and the same model with no instructions. A separate AI judge sees the two replies in random order, without labels, and grades each one against an IT lead's checklist for that request. Each run saves every reply and the judge's reasons to `evals/RESULTS.md` and updates the table above.

A full run is about 100 AI calls, so it costs a little money. `python -m evals.run --limit 5` is a quick trial run.

## Built with

| | |
|---|---|
| **Backend** | Python, FastAPI, SQLite |
| **AI** | OpenAI (structured outputs, web search), LangGraph for the agent workflow |
| **Frontend** | HTML, CSS, and JavaScript, no framework. Works on phones. |
| **Quality** | pytest, Playwright browser tests, Ruff, GitHub Actions, Docker |

## For developers

```bash
python run.py --no-browser   # once, to create .venv; then press Ctrl+C
.venv\Scripts\activate        # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest              # every test; no API key or cost
ruff check .                  # lint
python scripts/record_demo.py # re-record docs/demo.gif
```

Architecture diagrams, the ticket lifecycle, the API, and security notes are in **[docs/TECHNICAL.md](docs/TECHNICAL.md)**.

## Screenshots

| Technician dashboard | Ticket detail |
|---|---|
| ![Technician dashboard](docs/images/technician-dashboard.png) | ![Ticket detail](docs/images/ticket-detail.png) |

---

*Portfolio project. All people, companies, and data are fictional. The Technician Portal has no login on purpose, so visitors can explore both sides.*
