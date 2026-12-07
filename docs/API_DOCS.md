# CampusHire AI — REST API Reference (`/api/v1`)

Interactive OpenAPI documentation is automatically served at `GET /docs` and `GET /redoc`.

---

## Target Audience & Security Note
> Written for **technical evaluators, college placement cell reviewers, and contributors**.  
> Protected by **JWT Bearer Auth + Per-Student Ownership (OWASP API1/API2)**, **DPDP Act 2023 Consent & Owner-Only Erasure**, **SSRF IP/Host Allowlist**, **5 MB / Safe ZIP Validation**, and **Strict CORS**. Proprietary License (`All Rights Reserved` — see [LICENSE](../LICENSE)).

---

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Creates student account (requires `dpdp_consent_given: true`), returns Bearer JWT access token.
- `POST /api/v1/auth/login` — Authenticates email + PBKDF2-SHA256 password, returns Bearer JWT access token.
- `POST /api/v1/auth/demo-session` — Issues a scoped session for the synthetic `Aarav Sharma` demo fixture (`dpdp_consent_given: true`).
- `GET /api/v1/auth/me` — Returns current signed-in student profile and consent metadata.

---

## System & Health
- `GET /api/v1/health` — Returns service health, database connectivity, active phase capabilities, and embedding backend status.
- `GET /api/v1/agents/runs` — Lists structured audit logs and source references from agent executions (authenticated).

## Phase 1: Resume Intelligence Engine
- `POST /api/v1/resumes/upload` — Multipart upload (`file`: `.pdf`, `.docx`, `.txt`; **max 5 MB**, DPDP consent verified). Parses resume via `ResumeParserAgent`, generates 384-d semantic embeddings, encrypts & stores profile under `current_student.id`, returns `201`.
- `POST /api/v1/resumes/seed-demo` — Loads the **synthetic Aarav Sharma** (`sample_demo_resume.pdf`) demo profile & fixture (zero real student PII).
- `GET /api/v1/resumes` — Lists only the signed-in student's parsed resume profiles (latest first).
- `GET /api/v1/resumes/{resume_id}` — Returns full structured JSON profile, parser warnings, and embedding metadata (`403` if not owner).

## Phase 2: Autonomous Job Discovery & Verification
- `POST /api/v1/jobs/discover` — Runs `JobDiscoveryAgent` + `VerificationAgent` via the central orchestrator across approved sources (`greenhouse`, `lever`, `ddgs_search`, `career_page`, `curated_seeds`), filtered by target Indian cities and roles.
- `POST /api/v1/jobs/verify/{job_id}` — Re-runs `VerificationAgent` live against `source_url` and `application_url` with SSRF private-IP/redirect protection.
- `POST /api/v1/jobs/verify-payload` — Verifies a job posting payload with SSRF protection, known-job-host allowlist, and per-user rate limit (`15/min`).
- `GET /api/v1/jobs` — Filterable opportunity feed (`city`, `role_category`, `verification_status`, `employment_type`, `hide_suspicious`, `search`).
- `GET /api/v1/jobs/{job_id}` — Returns complete opportunity details plus verification audit history.

## Phase 3–6 Endpoints (Implemented)
- `POST /api/v1/matches/compute` & `GET /api/v1/matches` — `JobMatchingAgent` multi-factor scoring (configurable weights).
- `POST /api/v1/startups/discover` & `GET /api/v1/startups` — `StartupDiscoveryAgent` for Bengaluru & Hyderabad ecosystems.
- `POST /api/v1/referrals/import-csv`, `POST /api/v1/linkedin/import-zip`, `POST /api/v1/referrals/seed-demo`, & `GET /api/v1/referrals` — Consent-based LinkedIn Connections CSV / safe ZIP parser (5 MB cap, path-traversal/bomb check) & referral matcher scoped to the signed-in student. (`/linkedin/import-local` removed.)
- `GET /api/v1/privacy/status`, `GET /api/v1/privacy/export-vault`, `POST /api/v1/privacy/encrypt-vault`, & `DELETE /api/v1/privacy/purge` — Encryption telemetry, owner-only vault export, and DPDP permanent account/data erasure.
- `POST /api/v1/workflow/run` — Executes the autonomous workflow for the authenticated user.
