# Technical details

The engineering side of MiddleMan - TicketAI: architecture, AI workflow, data model, API, and security. For an overview, see the [README](../README.md).

## How it works

### System architecture

```mermaid
flowchart LR
    R[Requester chat<br/>/] -->|HTTP + JSON| API
    T[Technician Portal<br/>/tickets] -->|HTTP + JSON| API
    subgraph Backend [FastAPI backend: app/]
        API[api/<br/>routers] --> S[services/<br/>requester, technician,<br/>lifecycle, ai_turn, details, views]
        S --> RU[rules.py<br/>priority, escalation,<br/>transitions]
        S --> REPO[repository.py] --> DB[(SQLite)]
        S --> P[presence.py<br/>typing + AI activity]
        S --> W[ai/workflow.py<br/>LangGraph]
    end
    W --> TR[Triage Agent]
    TR --> N[Networking] & SW[Software] & H[Hardware] & SE[Security]
    N & SW & H & SE --> OAI[OpenAI Responses API<br/>+ web search]
    TR --> OAI
    S -. technician request:<br/>no AI call .-> REPO
```

**Core principle: the AI recommends and analyzes, and the backend validates and executes.** Model output never writes to the database directly. It becomes a plan of whitelisted, length-limited changes, checked against `rules.py` and applied in one transaction.

### One requester message

```mermaid
flowchart TD
    A[Requester sends message] --> L{Asked for a technician?}
    L -->|yes| ESC[Escalate: no AI call]
    L -->|no| O{Technician owns ticket?}
    O -->|yes| SAVE[Save message for the technician]
    O -->|no| B[Reserve AI budget<br/>atomic, rate-limited]
    B --> F{First message or unclear category?}
    F -->|yes| TR[Triage Agent: category, priority, impact flags]
    F -->|no| SP
    TR --> Q{Category clear?}
    Q -->|no| CQ[Clarifying question + quick replies]
    Q -->|yes| SP[Specialist Agent]
    SP --> WS{Research needed?}
    WS -->|yes| WEB[Web search, max 2 calls]
    WS -->|no| SP2
    WEB --> SP2[Reply + structured findings]
    SP2 --> RR{Reroute to another specialist?<br/>max 1 per message}
    RR -->|yes| SP
    RR -->|no| V{Ticket still the AI's?}
    V -->|no| DISCARD[Discard reply: a technician took over]
    V -->|yes| FIX{Requester confirmed the fix?}
    FIX -->|yes| AC[Thank them, start 30s auto-close]
    FIX -->|no| APPLY[Apply priority rules, early warning,<br/>steps, escalation]
```

### Ticket lifecycle

```mermaid
stateDiagram-v2
    [*] --> Open
    Open --> AITroubleshooting: AI starts
    Open --> Escalated: immediate human request
    AITroubleshooting --> Escalated: human requested / P1 / AI recommends / 4 failed steps
    AITroubleshooting --> Resolved: requester confirms the fix
    Escalated --> InProgress: technician claims or is assigned
    Escalated --> Resolved: requester confirms the fix
    InProgress --> Escalated: unassigned / escalated back to the queue
    InProgress --> Resolved: requester confirms, or technician records resolution
    Resolved --> Closed: 30s auto-close, or technician closes
    Resolved --> AITroubleshooting: requester writes again
    Resolved --> InProgress: requester writes again (technician-owned)
    Closed --> [*]
    AITroubleshooting: AI Troubleshooting
    InProgress: In Progress
    note right of AITroubleshooting
        An early warning (P1/P2) is a flag on the ticket,
        not a status: the AI keeps helping while
        technicians are already alerted.
    end note
```

### Human escalation

```mermaid
flowchart TD
    A[Requester asks for a human<br/>or an escalation rule fires] --> B{Already with a human?}
    B -->|yes| N[No duplicate: nothing changes]
    B -->|no| C[Same ticket: Escalated + reason + time<br/>atomic compare-and-set]
    C --> D[Ticket appears on the Ticket Dashboard<br/>with a Claim button and a Waiting timer]
    D --> E[Technician claims: In Progress, AI goes quiet]
    E --> F[Technician replies in the requester's chat<br/>with live typing indicators]
    F --> G[Resolution recorded: Resolved]
    G --> H[Closed]
```

### Early warning

```mermaid
flowchart TD
    A[Triage returns priority + impact flags] --> B[Backend applies priority floors]
    B --> C{P1 or P2?}
    C -->|no| D[Normal AI troubleshooting]
    C -->|yes| E[Warning flag + reason + time saved on the ticket]
    E --> F[Red ! next to the priority everywhere,<br/>warning panel at the top of the ticket]
    E --> G{P1 critical?}
    G -->|no| H[AI keeps helping while IT is aware]
    G -->|yes| I[Safe first steps only, then immediate escalation]
```

### Intelligent web research

```mermaid
flowchart TD
    A[Specialist Agent] --> B{Unfamiliar error code, version-specific bug,<br/>recent update, or vendor procedure?}
    B -->|no| C[Use existing technical knowledge]
    B -->|yes| D[OpenAI web search<br/>max 2 calls, official sources preferred]
    D --> E[Citations taken from the API response,<br/>never from model-written links]
    C --> F[Grounded troubleshooting recommendation]
    E --> F
```

### Database

```mermaid
erDiagram
    EMPLOYEES ||--o{ TICKETS : "requests"
    TECHNICIANS |o--o{ TICKETS : "assigned to"
    TICKETS ||--o{ MESSAGES : contains
    TICKETS ||--o{ TROUBLESHOOTING_STEPS : records
    TICKETS ||--o{ TICKET_EVENTS : logs

    EMPLOYEES {
        int id PK
        text name
        text department
        text email
    }
    TECHNICIANS {
        int id PK
        text name
        text specialization
    }
    TICKETS {
        int id PK
        int employee_id FK
        int technician_id FK
        text category
        text priority
        text status
        text diagnostic_summary
        int early_warning
        text escalation_reason
        text resolution_summary
        text auto_close_at
    }
    MESSAGES {
        int id PK
        int ticket_id FK
        text sender_type
        text content
        text suggested_replies
        int simulated
    }
    TROUBLESHOOTING_STEPS {
        int id PK
        int ticket_id FK
        text description
        text requester_result
        text outcome
    }
    TICKET_EVENTS {
        int id PK
        int ticket_id FK
        text event_type
        text old_value
        text new_value
    }
```

An `ai_usage` table stores one row per AI reply, with a salted hash of the visitor's IP, for cost limits and token accounting.

---

## Project structure

```
app/
  main.py            FastAPI app: middleware, error mapping, pages, routers
  config.py          Every setting, read from environment variables
  domain.py          The one definition of statuses, priorities, categories
  rules.py           Business rules: priority floors, early warning, transitions
  errors.py          Typed business errors (NotFound, Conflict, ...) -> HTTP codes
  db.py              SQLite connections, schema, automatic upgrades
  repository.py      All SQL (parameterized; compare-and-set transitions)
  presence.py        Live typing / "AI is replying" signals
  seed.py            Optional example tickets
  schemas.py         API request bodies
  api/               Routers: requester, technician, general (+ shared deps)
  services/          Use cases: requester, technician, lifecycle, ai_turn, details, views, limits
  ai/                OpenAI client, prompts, schemas, mock AI, LangGraph workflow, playbooks, knowledge search
  knowledge/         Contoso IT knowledge base (Markdown articles the specialists look up)
  static/            The web interface, served by FastAPI
    requester.html, technician.html
    css/             base (design system), requester, technician
    js/core/         api, dom, markdown, badges, messages, format, statuses, storage, nav, sidebar, mode-badge, toast
    js/requester/    main, conversation, composer, phrases
    js/technician/   main, dashboard, archived, ticket-table, feed, drawer, panels, resolve-dialog
tests/               pytest: requester, technician, AI workflow, assistant v2, limits, benchmark harness
  e2e/               Browser tests (Playwright): both portals, phone layout, no-flicker polling
evals/               Benchmark: plain chat vs. MiddleMan v1 vs. v2; practice set, independent final exam, results
docs/                This file, AI_QUALITY.md, the demo GIF, and screenshots
scripts/             record_demo.py (demo GIF + screenshots), check_openai.py (API key check)
run.py               One-command local start
Dockerfile, compose.yaml   Container image and one-command Docker start
pyproject.toml       Ruff and pytest settings
```

## Recent activity

The dashboard's **Recent activity** card lists ticket milestones only: escalations, early warnings,
assignments, reopens, and closures. Routine AI messages and step checkboxes are left out so it stays readable.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health check and current AI mode |
| GET | `/api/meta` | Employees, technicians, priorities, statuses, demo usage |
| GET / POST | `/api/my-tickets` | The visitor's tickets / open a new ticket |
| GET | `/api/my-tickets/{id}` | One conversation, with quick replies and live activity |
| POST | `/api/my-tickets/{id}/messages` | Requester message → AI workflow |
| POST | `/api/my-tickets/{id}/escalate` | Ask for a technician |
| POST | `/api/my-tickets/{id}/resolve` | Confirm the fix (starts auto-close) |
| POST | `/api/my-tickets/{id}/typing` | Typing heartbeat |
| GET | `/api/tickets` | All tickets (technician) |
| GET | `/api/tickets/{id}` | Full ticket detail and handoff |
| PATCH | `/api/tickets/{id}` | Priority, status, assigned tech (`null` unassigns), resolution |
| POST | `/api/tickets/{id}/claim` | Claim a ticket |
| POST | `/api/tickets/{id}/acknowledge-warning` | Acknowledge an early warning |
| POST | `/api/tickets/{id}/notes` | Internal note |
| POST | `/api/tickets/{id}/messages` | Reply in the requester's chat |
| POST | `/api/tickets/{id}/typing` | Technician typing heartbeat |
| PUT | `/api/tickets/{id}/details` | Edit requester & issue details (stops AI updates) |
| PATCH | `/api/tickets/{id}/steps/{step_id}` | Mark a troubleshooting step tried / didn't work |
| GET | `/api/dashboard` | Metrics from live database counts |
| GET | `/api/feed` | Recent ticket milestones across all tickets |

Status codes used:
- 200 / 201 / 204: success.
- 400: missing or invalid visitor ID.
- 404: not found, or not your ticket.
- 409: invalid transition, a duplicate, or a ticket that's busy.
- 422: validation error.
- 429: rate limit.
- 503: the AI is unavailable or busy (the message is still saved).

## Security considerations

- **API key:** it lives only in `.env` on the server. It is never in source code, git, the browser, or logs.
- **SQL:** all queries are parameterized, and dynamic UPDATEs use a whitelist of columns.
- **Validated values:** status, priority, and category are enforced by shared types, Pydantic, and database `CHECK` constraints.
- **Rendering:** all text is HTML-escaped before rendering, and a strict Content Security Policy allows only the app's own scripts.
  - Links written inside chat messages are shown as plain text. Only verified citation sources are clickable.
- **Prompt safety:** prompts treat ticket text and web pages as data, not instructions. Business rules run in Python, so messages can't change priority or status logic.
- **Agent limits:** agents never ask for passwords, MFA codes, or keys. Destructive or admin-level work goes to humans, and the app never executes commands.
- **Visitor privacy:** visitor IPs are stored only as salted hashes. Requester actions work only on tickets created from the same browser.
- **Abuse limits:**
  - An atomic AI-budget reservation, which parallel requests can't bypass.
  - Failed AI calls count toward the budget.
  - Per-visitor write rate limits.
  - A cap on concurrent AI turns.
  - At most 2 web searches and 1 reroute per reply.

## Configuration

All settings live in `.env` (see `.env.example`). The most useful ones:

| Setting | Default | Meaning |
|---|---|---|
| `OPENAI_MODEL` | — | Model used by every agent |
| `AUTO_CLOSE_SECONDS` | 30 | Countdown after the requester confirms a fix |
| `DEMO_MESSAGE_LIMIT` | 0 (off) | AI replies per visitor per `DEMO_WINDOW_HOURS` (set 20 for a public demo) |
| `GLOBAL_DAILY_AI_LIMIT` | 500 | Live AI replies per day across everyone, then simulated replies |
| `MAX_CONCURRENT_AI_TURNS` | 8 | AI requests in flight at once |
| `MAX_WEB_SEARCHES` | 1 | Web searches per AI reply (each adds a few seconds; 0 turns search off) |
| `REASONING_EFFORT` | low | How much the model "thinks" before replying; lower is faster. Empty uses the model's default |
| `SEED_DEMO_DATA` | false | Insert example tickets on an empty database |
| `ASSISTANT_VERSION` | 2 | 2 = improved assistant (playbooks, knowledge base, style guide). 1 = the original, for comparison |
| `TRUST_PROXY_HEADERS` | false | Read the visitor IP from `X-Forwarded-For` (hosting only) |

## Known limitations

- **No authentication or role enforcement,** by design for the demo. The Technician Portal is open to anyone, so anything typed into the demo is visible to other visitors (the header says so).
- **Simulated identities:** requester identities are chosen from a dropdown.
- **Polling instead of WebSockets:** updates arrive by polling (every 2–4 seconds).
- **Single process:** live presence is kept in memory, and SQLite suits one server instance.

## Deployment (hosted demo)

Any Python or Docker host works (a `Dockerfile` is included). Example settings:
- **Build:** `pip install -r requirements.txt`
- **Start:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment:**
  - `OPENAI_API_KEY` and `OPENAI_MODEL`.
  - `TRUST_PROXY_HEADERS=true`, so limits use the real visitor IP.
  - A random `IP_HASH_SALT`.
  - `DEMO_MESSAGE_LIMIT=20`.
  - `SEED_DEMO_DATA=true`.
- **Spending cap:** also set a monthly budget on the OpenAI project as a hard backstop.

## Future improvements

- Real authentication and role-based access for production use
- Grow the knowledge base automatically from resolved tickets
- WebSocket push updates and technician notifications
- A managed database for multi-instance hosting
