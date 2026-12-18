<div align="center">

# Nexora

**An operations platform that triages, routes and assigns every request the moment it arrives, then tells you when the numbers move.**

[**Live demo**](https://nexora-one-khaki.vercel.app) &nbsp;·&nbsp; [Case study](https://rutendo-simango-portfolio.vercel.app/case-study/13) &nbsp;·&nbsp; [Features](#what-it-does) &nbsp;·&nbsp; [Engineering decisions](#engineering-decisions-worth-reading) &nbsp;·&nbsp; [Run it locally](#running-it-locally)

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js_16-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Tests](https://img.shields.io/badge/tests-260_passing-2EA44F)

<img src="docs/screenshots/dashboard.png" alt="Nexora operations dashboard showing the request queue, priority mix and queue health" width="900">

</div>

## At a glance

| Triage | Assignment | Access control | Analytics |
|---|---|---|---|
| Ordered rules set category, priority and department. A dry-run endpoint previews a rule before you save it. | Work goes to the agent with the fewest active tickets in the department, and they are notified. | Four roles. Visibility is enforced in the SQL query, and hidden tickets return `404`. | Seasonally adjusted anomaly detection, resolution time, SLA and a forecast. |

<table>
<tr>
<td width="50%"><img src="docs/screenshots/dashboard.png" alt="Dashboard: queue, filters, priority mix"><br><sub><b>Dashboard.</b> Live queue with filters, search, priority mix and queue health.</sub></td>
<td width="50%"><img src="docs/screenshots/ticket-panel.png" alt="Request panel with status transitions, priority, assignment, comments and history"><br><sub><b>Request panel.</b> Only legal status transitions are offered; priority, assignment, comments and history sit in one place.</sub></td>
</tr>
</table>

## Try the demo

Sign in at the live demo with any of these accounts (public by design; the data is synthetic).

| Email | Password | Role |
|---|---|---|
| `admin@nexora.test` | `nexora-demo-2026` | Admin |
| `manager@nexora.test` | `nexora-demo-2026` | Manager |
| `agent@nexora.test` | `nexora-demo-2026` | Agent |
| `user@nexora.test` | `nexora-demo-2026` | Requester |

> The demo ships with a pre-seeded database of 429 tickets across 90 days. Sign in as **manager** to see everything. Writes work but reset when the serverless instance recycles (see [Deployment](#deployment)).

## How a request flows

```mermaid
flowchart LR
    A[New request] --> B{Rules engine}
    B -->|category, priority, department| C[Least-loaded agent]
    C --> D[Notification]
    B --> E[(Activity trail)]
    F[Daily ticket volume] --> G[Remove weekday seasonality] --> H[MAD + Poisson tests] --> I[Anomaly alert]
```

---

## Contents

- [What it does](#what-it-does)
- [Engineering decisions worth reading](#engineering-decisions-worth-reading)
- [Tech stack](#tech-stack)
- [Running it locally](#running-it-locally)
- [Command line tools](#command-line-tools)
- [API](#api)
- [Tests](#tests)
- [Deployment](#deployment)
- [Known limitations](#known-limitations)

---

## What it does

### Automatic triage
Ordered keyword rules read each new request and set its category, priority and department. First match wins, so rule order expresses specificity. A dry-run endpoint (`POST /rules/test`) shows what a rule would do before you save it, and every decision is written to the ticket's activity trail with the rule that fired.

### Balanced assignment
Work is given to whoever has the fewest **active** tickets in the target department. Resolved, closed and cancelled tickets don't count against capacity. That agent is notified immediately.

### Role-based access control
Four roles, with visibility enforced in the SQL query rather than hidden in the interface:

| Role | Sees | Can do |
|---|---|---|
| User | Their own requests | Create, comment |
| Agent | Assigned + unassigned | Change status on their own tickets |
| Manager | Everything | Assign, set priority, set due dates |
| Admin | Everything | The above, plus users, rules and departments |

Hidden tickets return `404`, not `403` — a `403` would confirm the row exists.

### A workflow that holds
A real state machine, not a free-text status field:

```
open ──→ in_progress ──→ resolved ──→ closed
 │            │              │
 │            └──→ open      └──→ open   (reopen)
 └──→ cancelled ←──┘
```

Illegal transitions are rejected with `422`. Lifecycle timestamps (`resolved_at`, `closed_at`) are derived from the transition and never client-supplied. Every ticket carries threaded comments and a full activity history.

### Analytics and anomaly detection
Volume trends, resolution time (median and p90, because the distribution is right-skewed), SLA compliance, workload distribution, recurring themes, and a Holt's-linear forecast.

Anomaly detection is the interesting part — see below.

### An AI layer that cannot hallucinate its way into your data
Classification, urgency scoring, sentiment, summarisation and reply drafts. Everything is **advisory**: stored as a suggestion for a human to accept, never applied automatically.

Two backends behind one interface:
- **`heuristic`** (default) — lexicons and extraction. Free, offline, no API key.
- **`claude`** — the Anthropic API, used only when `AI_PROVIDER=claude` and a key is set.

---

## Engineering decisions worth reading

**Anomaly detection uses median and MAD, not mean and standard deviation.** A single large spike inflates a standard deviation enough to hide itself; the median absolute deviation is unaffected by up to half the points.

**Counts are additionally checked against a Poisson tail.** Both tests must agree before anything is reported, which is what keeps "2 tickets became 3, that's +50%!" out of the dashboard.

**Day-of-week seasonality is removed before judging.** Operational volume is strongly weekly — weekdays run several times busier than weekends. Comparing a Sunday against a pooled baseline makes quiet weekends look like outages *and* hides genuinely busy Mondays. Nexora estimates a multiplicative factor per weekday and deseasonalises before running the detector, keeping the full baseline rather than the four points a "same weekday only" window would leave.

**A flat history still has variance.** When a series has zero observed spread, the detector falls back to the count model's own variance via the Anscombe transform (`2√(x+⅜)`), which stays accurate in the low tail where `√λ` does not. Without this, 4/day jumping to 40/day went undetected.

**Week-over-week comparisons are truncated like-for-like.** A Tuesday is compared against the first two days of prior weeks, never against full seven-day weeks — the most common way these numbers mislead.

**Significance is not enough to report something.** A movement must clear both a z-threshold *and* a 15% effect size. A statistically significant 6% drift is noise to an operations team.

**Filters cannot widen visibility.** Every analytics and search query is built on top of the same row-level scope. Filtering by another user's id returns nothing rather than their tickets — there's a test for it.

**Automation and humans are distinguishable in the audit trail.** Rule-driven changes are logged with a null actor; accepting an AI suggestion is logged as the person who accepted it.

---

## Tech stack

**Backend** — Python 3.11, FastAPI, SQLAlchemy 2.0, PostgreSQL, bcrypt, PyJWT, pytest.
**Frontend** — Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4.
**Statistics** — the Python standard library. No numpy, pandas or scipy; every method used is a few dozen lines and stays dependency-free and testable.
**Charts** — hand-built inline SVG. No charting library.

---

## Running it locally

**Prerequisites:** Python 3.11+, Node 20+, Docker.

```bash
git clone https://github.com/Rutendof/nexora.git
cd nexora
```

### 1. Database (optional)

The backend runs without a database server: by default it creates a local SQLite file seeded with demo data. To use PostgreSQL instead:

```bash
cp .env.example .env        # set POSTGRES_PASSWORD
docker compose up -d
```

Postgres 17 starts on port **5433**. Then set `DATABASE_URL` in `backend/.env` (see `backend/.env.example`).

### 2. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
cp .env.example .env

python -m app.cli init-db
python -m app.cli create-admin you@example.com

uvicorn app.main:app --reload --port 8010
```

Interactive API docs: **http://localhost:8010/docs**

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000**.

> The frontend proxies the API through its own origin (`/api/*` → the backend, configured in `next.config.ts`). This keeps the session cookie first-party, which is required for the auth middleware to see it and for mobile browsers that block third-party cookies.

### 4. Optional: populate it

```bash
cd backend
python -m app.cli seed-automation    # departments, categories, routing rules
python -m app.cli seed-demo-data     # ~90 days of tickets, with a planted anomaly
```

---

## Command line tools

```bash
python -m app.cli init-db                 # create any missing tables
python -m app.cli create-admin <email>    # create or promote an administrator
python -m app.cli list-users
python -m app.cli seed-automation         # departments, categories, routing rules
python -m app.cli seed-demo-data [days]   # realistic ticket history
python -m app.cli build-demo-db           # rebuild the bundled SQLite demo database
```

---

## API

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register` · `POST /auth/login` · `POST /auth/logout` · `GET /auth/me` |
| Tickets | `GET|POST /tickets` · `GET /tickets/{id}` · `PATCH /tickets/{id}` · `/assign` · `/priority` · `/status` · `/transitions` |
| Comments & history | `GET|POST /tickets/{id}/comments` · `GET /tickets/{id}/activity` |
| Automation | `GET|POST /rules` · `PATCH|DELETE /rules/{id}` · `POST /rules/test` · `/categories` · `/departments` |
| Notifications | `GET /notifications` · `/unread-count` · `PATCH /{id}/read` · `POST /read-all` |
| Analytics | `GET /analytics` · `/volume` · `/resolution` · `/sla` · `/workload` · `/recurring` · `/anomalies` · `/weekly` · `/forecast` |
| AI | `GET /ai/status` · `POST /ai/tickets/{id}/analyse` · `/summary` · `/suggest-reply` · `POST /ai/insights/{id}/apply` |
| Users | `GET /users` (admin) · `GET /users/assignable` (manager+) · `PATCH /users/{id}/role` |

Ticket listing supports `search`, `status`, `priority`, `department_id`, `assigned_to`, `unassigned`, `created_by`, `due_before`, `sort_by`, `order`, `page` and `page_size`, and returns a paginated envelope.

---

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest -q
```

**260 tests**, covering:

| Suite | What it pins down |
|---|---|
| `test_permissions.py` | The full RBAC matrix — every route as every role |
| `test_workflow.py` | Legal and illegal transitions, lifecycle timestamps, comments |
| `test_search.py` | Filtering, sorting, pagination, and that filters can't widen visibility |
| `test_automation.py` | Rule matching, least-loaded assignment, notification |
| `test_analytics_stats.py` | The statistics in isolation — MAD, Poisson, Holt's linear |
| `test_seasonality.py` | That a quiet Sunday isn't an anomaly and a dead Monday is |
| `test_ai.py` | Grounding guarantees: summaries quote the source, ids can't be invented |

Tests run against in-memory SQLite, so they need no database server.

---

## Deployment

Both halves deploy to Vercel: the frontend as a Next.js app, the backend as a Python function (`backend/api/index.py`).

Backend environment variables:

```bash
DATABASE_URL=postgresql://...        # or sqlite:////tmp/nexora.db for a demo
JWT_SECRET_KEY=<openssl rand -hex 32>
CORS_ORIGINS=https://your-frontend.vercel.app
COOKIE_SECURE=true
COOKIE_SAMESITE=lax
```

Frontend:

```bash
NEXT_PUBLIC_API_URL=/api
API_PROXY_TARGET=https://your-backend.vercel.app
```

The live demo runs on a **bundled SQLite file** (`backend/demo/nexora-demo.db`) copied to `/tmp` at cold start — no database server, no provisioning. Writes work but are lost when the instance recycles. Moving to a real database is a one-line change to `DATABASE_URL`; no code changes.

---

## Known limitations

Stated plainly, because a README that only lists strengths isn't much use:

- **No migrations.** Schema changes have been applied with `create_all` and hand-written `ALTER TABLE`. Alembic should go in before this is deployed anywhere that holds real data.
- **The demo database is ephemeral** and its credentials are public by design.
- **No CSRF token.** `SameSite=Lax` covers the common cases, not all of them.
- **The free AI backend is keyword-and-frequency work**, not language understanding. It reads explicit wording well and sarcasm badly.
- **Registration is open** to anyone who can reach the API; privilege only comes from an admin or the CLI.
- **The frontend lags the API.** Rule administration, department management and user administration exist as endpoints with no interface yet.

---

## Licence

MIT
