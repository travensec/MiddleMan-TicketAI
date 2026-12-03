# Technical Documentation

How MiddleMan is built. For an overview, see the [README](../README.md).

## Architecture

```mermaid
flowchart LR
    U[Chat page] --> API[FastAPI backend]
    T[Technician portal] --> API
    API --> W[LangGraph workflow]
    W --> TR[Triage agent]
    TR --> SP[Specialist agents:<br/>networking, software,<br/>hardware, security]
    KB[(Knowledge base)] --> SP
    SP --> OAI[OpenAI API]
    API --> R[Business rules]
    R --> DB[(SQLite)]
```

**Design principle: the AI recommends, the application decides.** The AI returns structured suggestions (category, priority, reply, troubleshooting steps). Python rules then decide priority, escalation, and ticket status, and only allowed changes are written to the database.

**What happens when someone sends a message:**

1. On the first message, the triage agent picks a category and priority. If the issue is unclear, it asks one clarifying question.
2. The matching specialist agent looks up relevant knowledge-base articles and writes a reply with troubleshooting steps. It can hand the ticket to another specialist once, and search the web once if needed.
3. The rules check whether a technician is needed (a critical issue, an incident playbook, several failed steps, or a direct request). If so, the ticket moves to the technician dashboard with the conversation and the AI's diagnosis attached.
4. Once a technician claims the ticket, the AI stops replying and the technician chats with the person directly.

## Ticket Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Open
    Open --> AITroubleshooting: AI starts helping
    AITroubleshooting --> Escalated: needs a technician
    Escalated --> InProgress: technician claims it
    AITroubleshooting --> Resolved: person confirms the fix
    InProgress --> Resolved: fix confirmed or recorded
    Resolved --> Closed
    Closed --> [*]
    AITroubleshooting: AI Troubleshooting
    InProgress: In Progress
```

## Project Structure

| Path | Contents |
|---|---|
| `app/ai/` | LangGraph workflow, prompts, incident playbooks, knowledge-base search, OpenAI client |
| `app/api/`, `app/services/` | API routes and the logic behind them |
| `app/rules.py` | Priority, escalation, and status rules |
| `app/repository.py`, `app/db.py` | SQLite schema and all database queries |
| `app/knowledge/` | Internal IT articles for the fictional company Contoso |
| `app/static/` | Web interface (HTML, CSS, JavaScript) |
| `tests/` | Unit, API, and browser tests |
| `evals/` | AI benchmark: test requests, grader, and results |

The database has tables for employees, technicians, tickets, messages, troubleshooting steps, and a ticket event log.

## Security

- The API key is kept in `.env` on the server only, never in code, git, or the browser.
- All database queries are parameterized, and status and priority values are validated.
- All text is escaped before display, with a strict Content Security Policy.
- Ticket text and web pages are treated as data, never as instructions to the AI.
- The AI never asks for passwords or MFA codes, and never runs commands.
- Each browser sees and changes only its own tickets, and tickets are deleted after 7 days of inactivity.
- Per-visitor message limits and a daily cap keep AI costs under control. Visitor IPs are stored only as salted hashes.

## Configuration

All settings live in `.env` (see `.env.example`). The main ones:

| Setting | Default | Meaning |
|---|---|---|
| `OPENAI_API_KEY`, `OPENAI_MODEL` | — | Enables the real AI. Without a key, replies are simulated. |
| `DEMO_MESSAGE_LIMIT` | 0 (off) | AI replies per visitor per day (use 20 for a public demo) |
| `GLOBAL_DAILY_AI_LIMIT` | 500 | AI replies per day across all visitors |
| `MAX_WEB_SEARCHES` | 1 | Web searches per AI reply (0 turns search off) |
| `REASONING_EFFORT` | low | How much the model "thinks" before replying (lower is faster) |
| `ASSISTANT_VERSION` | 2 | 2 is the improved assistant; 1 is the original, kept for comparison |
| `TICKET_RETENTION_DAYS` | 7 | Tickets untouched this long are deleted |
| `TRUST_PROXY_HEADERS` | false | Set to true when hosted behind a proxy, so limits see each real visitor |

## Hosting

Any Python or Docker host works (a `Dockerfile` is included). Set `OPENAI_API_KEY`, `OPENAI_MODEL`, `DEMO_MESSAGE_LIMIT=20`, `TRUST_PROXY_HEADERS=true`, and a random `IP_HASH_SALT`, and set a monthly budget on the OpenAI account as a hard spending cap.

## Known Limitations

- No login, by design for the demo. Each browser sees only its own tickets, so every visitor gets a private, blank demo.
- Updates arrive by polling every few seconds rather than WebSockets.
- SQLite and in-memory presence suit a single server instance.
