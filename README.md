# UC13 POC — Earshot

Full-coverage QA and compliance scoring for a contact centre. Earshot reviews every call and chat,
not a sample: it works out what each interaction obliged the rep to say and do, checks whether
that happened and whether what the rep said about the product was true on that date, then groups
failures and looks for an organisational cause. A compliance officer approves every exception and
a team leader approves every coaching packet.

Demo client: **Cedarline Health Insurance** (fictional), three plans, one batch week (9–13 Nov
2026). The design is [`docs/architecture.md`](docs/architecture.md). Items marked **[to confirm]**
still need Shubham's sign-off.

## Stack

| Layer | Choice |
| --- | --- |
| Frontend | React 18 + Vite + Tailwind 4, deployed to Azure Static Web Apps |
| Backend | FastAPI (Python 3.13) in an Azure Container App |
| Orchestration | LangGraph: a plain-code Supervisor with fixed routing; 3 agents, 4 model calls, 7 deterministic services |
| LLM | Azure OpenAI (Foundry), built lazily in `backend/app/core/llm.py` |
| Database | PostgreSQL (local Docker for dev, a separate database on the shared server when hosted), plain SQL migrations |
| Files | `data/` in this repo (no Blob Storage) |

## Ports

| Service | Port | Why |
| --- | --- | --- |
| Backend | 8011 | 8000 = Overturn, 8001 = ClaimGuard, 8002 = Sentinel, 8003 = Verity, 8008 = FirstFix; 8011 = UC13 |
| Frontend (Vite) | 3011 | Proxies `/api` to 8011 |
| PostgreSQL | 5441 | `docker-compose.postgres.yml` |

## Run it

```bash
# Mock data check (no database needed)
python3 -m venv .venv && source .venv/bin/activate && pip install pyyaml
python data/mock-data/validate.py

# Backend
cd backend && pip install -e ".[dev]" && pytest
uvicorn app.main:app --reload --port 8011

# Frontend
cd frontend && npm install && npm run dev     # http://localhost:3011

# Database
docker compose -f docker-compose.postgres.yml up -d
```

## Layout

```
backend/             FastAPI app: api, core, graphs (agents, model_calls, workflow), services, tools, schemas, db, scripts; tests/
frontend/            React app: the five screens (placeholders)
data/mock-data/      fictional mock data + answer key (the reference for expected results)
  01_transcripts/    calls and chats, one file per interaction
  02_documents/      terms versions, knowledge articles, scripts, policies (read by agents)
  03_structured/     reps, products, change logs, training, interactions, customers, case log (read by tools)
  04_config/         parameters.yaml, rubric, obligation matrix, severity table
  05_answer_key/     expected results; never loaded by the app, never shown to a model
data/replay/         recorded model replies so agent tests run without a model
data/uploads/        local uploads (gitignored)
contracts/           API contracts shared with the frontend
docs/                design docs and open questions
doc-internal/        BRD, one-pager, solution design, WBS, standup notes (local only, gitignored)
```

## Conventions

- Every number, status or verdict the UI shows comes from deterministic code or from a model
  output that code has checked against its evidence. Never from an unchecked model call.
- Tools and services never call an LLM. Agents and model calls live in `backend/app/graphs/`.
- Same input, same output: no clock or randomness inside a service. Complaint windows are judged
  as of `EVALUATION_DATE` in `parameters.yaml`, never today's date.
- The app never reads `05_answer_key/`; a test enforces it.
- Mock data is fictional, and its answer key is what tests check against.
- One change per PR, branched from the branch it depends on. Reference WBS IDs in commits.
- Never commit `.env`, `doc-internal/`, `CLAUDE.md`, `.claude/` or the WBS.
