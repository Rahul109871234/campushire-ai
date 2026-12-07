# CampusHire AI — Autonomous Internship & Job Discovery Platform

> **Target Audience:** Technical evaluators, college placement cell reviewers, and backend/frontend contributors.  
> Intelligent opportunity discovery, verification, matching, and referral copilot initially tailored for **PDPM IIITDM Jabalpur** students targeting internships and entry-level roles across **Bengaluru, Hyderabad, Pune, Mumbai, Delhi NCR, and Remote India**.  
> **License:** Proprietary — All Rights Reserved ([LICENSE](LICENSE)).

---

## Core Principles & Integrity Guardrails

1. **Zero Fabrication**: Never invent candidate skills, GPA, stipends, application deadlines, or eligibility criteria. Missing fields remain `null` / `Not published`.
2. **Evidence-Backed Verification**: Every opportunity stores its `source_url`, `application_url`, `discovered_at`, and `last_verified_at`. Roles are classified as `Verified`, `Listed`, `Unverified`, or `Expired`.
3. **Human-in-the-Loop Outreach**: No external message, email, or application is ever sent without explicit student approval.
4. **Permitted Sources Only**: Discovers via official APIs (Greenhouse, Lever), public RSS/search feeds, and accessible career pages—respecting `robots.txt`, rate limits, and authentication boundaries. Never scrapes private LinkedIn data.
5. **Security & DPDP Act 2023 Compliance**: Mandatory Bearer JWT authentication, per-student BOLA ownership checks (`403` cross-user guard), SSRF host/IP allowlisting, explicit DPDP consent gate + owner-only `"Delete My Data & Account"`, 5 MB / safe ZIP upload caps, and restricted CORS.
6. **Honest Scoring**: Match scores represent transparent, configurable multi-factor alignment—never a hiring probability.

---

## Who Pays (Business Model)
- **Colleges:** Annual subscription for the placement cell tracking & analytics dashboard (**Dashboard Portal: Planned**).
- **Startups & Companies:** Fee to post verified roles or access matched student shortlists (**Employer Portal: Planned**).
- **Students:** Always free.

---

## Phased Delivery Roadmap

| Phase | Scope | Status |
| :--- | :--- | :--- |
| **Phase 1** | **Resume Intelligence Engine & Student Dashboard** (JWT Auth + DPDP Consent, PDF/DOCX parsing, structured JSON, 384-d semantic embeddings, synthetic `Aarav Sharma` demo fixture, Overview + My Resume UI) | Implemented & Tested |
| **Phase 2** | **Autonomous Job Discovery & Verification Agent** (Greenhouse, Lever, public career pages, permitted search, scam/duplicate/expiry/payment-request detection, Jobs Explorer UI) | Implemented & Tested |
| **Phase 3** | **AI Job Matching Engine** (Configurable weights: 30/25/20/15/10, explainable strengths/gaps/prep/priority) | Implemented & Tested |
| **Phase 4** | **Startup Intelligence & Referral Network** (Bengaluru & Hyderabad startup directory, LinkedIn Connections CSV parser) | Implemented & Tested |
| **Phase 5** | **Outreach Copilot & Application Tracker** (Approval-gated message drafts, follow-up reminders, pipeline tracker) | Implemented & Tested |
| **Phase 6** | **IIITDM Jabalpur Community Platform** (Opt-in profile sharing, verified opportunity feed, anonymous analytics) | Implemented & Tested |

---

## Project Structure

```text
campushire-ai/
├── backend/
│   ├── app/
│   │   ├── agents/          # Modular agents + BaseAgent & Orchestrator
│   │   ├── api/             # FastAPI versioned routers (/api/v1)
│   │   ├── core/            # Settings, DB engine, logging, LLM abstraction
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── schemas/         # Pydantic v2 request/response schemas
│   │   └── services/        # Business services, embeddings, text extraction
│   ├── data/                # Curated seed datasets & synthetic Aarav Sharma demo resume (sample_demo_resume.pdf/.docx)
│   ├── tests/               # Unit, integration & security tests (pytest)
│   ├── Dockerfile
│   ├── requirements.txt
│   └── requirements.lock    # Pinned dependency lockfile
├── frontend/                # Next.js (App Router) + TypeScript + Tailwind CSS
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   └── API_DOCS.md
├── .github/workflows/       # CI checks (test & build)
├── .env.example
└── docker-compose.yml
```

---

## Quick Start (Local Development)

### 1. Environment Setup
Copy `.env.example` to `.env` and adjust values as needed (`CAMPUSHIRE_JWT_SECRET`, `CAMPUSHIRE_ENCRYPTION_KEY`, `CORS_ORIGINS`). By default, local development uses SQLite (`./backend/data/campushire.db`) and offline deterministic hash/TF-IDF embeddings so you can run and test immediately with zero external dependencies. *(PostgreSQL + `pgvector` SQL indexing and Redis + Celery distributed worker queues are **Planned** for horizontal scale; current execution uses FastAPI async lifespan tasks and in-process Python cosine similarity.)*

### 2. Backend (FastAPI)
```bash
cd backend
python -m pip install -r requirements.lock
uvicorn app.main:app --reload --port 8000
```
API docs are served at `http://localhost:8000/docs`.

### 3. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.

### 4. Docker Compose (Full Production Stack)
```bash
docker compose up --build
```
Starts PostgreSQL (`pg16`) and FastAPI/Next.js containers. *(Redis / Celery worker queues & `pgvector` SQL ANN indexes: **Planned**.)*

### 5. Running Tests
```bash
cd backend
pytest -v
```
