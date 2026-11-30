# CampusHire AI — REST API Reference (`/api/v1`)

Interactive OpenAPI documentation is automatically served at `GET /docs` and `GET /redoc`.

---

## System & Health
- `GET /api/v1/health` — Returns service health, database connectivity, active phase capabilities, and embedding backend status.
- `GET /api/v1/agents/runs` — Lists structured audit logs and source references from agent executions.

## Phase 1: Resume Intelligence Engine
- `POST /api/v1/resumes/upload` — Multipart upload (`file`: `.pdf`, `.docx`, `.txt`; optional `student_name`, `college`, `graduation_year`, `preferred_locations`). Parses resume via `ResumeParserAgent`, generates semantic embeddings, stores structured profile, returns `201`.
- `POST /api/v1/resumes/seed-demo` — Loads the attached **Bandari Shaurya** (PDPM IIITDM Jabalpur, B.Tech CSE 2027) test profile & sample resume fixture.
- `GET /api/v1/resumes` — Lists parsed student resume profiles (latest first).
- `GET /api/v1/resumes/{resume_id}` — Returns full structured JSON profile, parser warnings, and embedding metadata.

## Phase 2: Autonomous Job Discovery & Verification
- `POST /api/v1/jobs/discover` — Runs `JobDiscoveryAgent` + `VerificationAgent` via the central orchestrator across approved sources (`greenhouse`, `lever`, `ddgs_search`, `career_page`, `curated_seeds`), filtered by target Indian cities and roles.
- `POST /api/v1/jobs/verify/{job_id}` — Re-runs `VerificationAgent` live against `source_url` and `application_url`, refreshing `verification_status` and `last_verified_at`.
- `POST /api/v1/jobs/verify-payload` — Verifies an arbitrary job posting payload (useful for testing scam/payment/expiry rules and student-submitted links).
- `GET /api/v1/jobs` — Filterable opportunity feed (`city`, `role_category`, `verification_status`, `employment_type`, `hide_suspicious`, `search`).
- `GET /api/v1/jobs/{job_id}` — Returns complete opportunity details plus verification audit history.

## Phase 3–6 Endpoints (Implemented)
- `POST /api/v1/matches/compute` & `GET /api/v1/matches` — `JobMatchingAgent` multi-factor scoring (configurable weights).
- `POST /api/v1/startups/discover` & `GET /api/v1/startups` — `StartupDiscoveryAgent` for Bengaluru & Hyderabad ecosystems.
- `POST /api/v1/referrals/import-csv`, `POST /api/v1/referrals/seed-demo`, & `GET /api/v1/referrals` — User-provided LinkedIn Connections CSV parser & matcher.
- `POST /api/v1/outreach/draft`, `GET /api/v1/outreach`, `POST /api/v1/outreach/{id}/approve`, `POST /api/v1/outreach/{id}/reject` — Approval-gated `OutreachGenerationAgent`.
- `GET/POST/PATCH /api/v1/applications` & `GET /api/v1/applications/summary` — Application pipeline & follow-up reminders.
- `PATCH /api/v1/students/{id}/privacy`, `GET/POST /api/v1/community/posts`, `POST /api/v1/community/posts/{id}/upvote`, `GET /api/v1/community/analytics` — IIITDM Jabalpur shared verified opportunities & anonymous analytics.
- `POST /api/v1/workflow/run` — Executes the full 12-step autonomous workflow.
