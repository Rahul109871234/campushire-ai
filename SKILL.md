---
name: campushire-ai
description: Integrate with the CampusHire AI REST API to discover and verify internships/startup roles, match resumes, find warm LinkedIn referrers, tailor Jake's-Resume X-Y-Z ATS resumes (DOCX/PDF), draft outreach, and track applications.
---

# CampusHire AI — Agent API Skill

Use this skill when an AI agent needs to run CampusHire AI workflows via HTTP.

## Base URL & Discovery
- **Local Default:** `http://127.0.0.1:8000`
- **LLM Guide:** `GET /llms.txt`
- **OpenAPI Spec:** `GET /openapi.json`
- **Agent Tool Manifest:** `GET /api/v1/agent/manifest`
- **Authentication:** Pass `Authorization: Bearer <token>` (obtained from `POST /api/v1/auth/register` with `dpdp_consent_given: true` or `POST /api/v1/auth/login`) and optional `X-API-Key: <CAMPUSHIRE_API_KEY>` when configured.

## 1. One-Call Autonomous Pipeline (`POST /api/v1/agent/run`)
Pass `resume_id` (or raw `resume_text`) and optionally `job_url` / `company_name` / `job_title` / `job_description`:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/agent/run \
  -H "Content-Type: application/json" \
  -d '{
    "resume_text": "B.Tech CSE 2027 student with Python, FastAPI, React, Docker, PostgreSQL...",
    "company_name": "Sarvam AI",
    "job_title": "AI Engineer Intern",
    "top_k": 5,
    "include_tailored_resume": true,
    "include_outreach_draft": true
  }'
```

Returns:
- `top_matched_jobs` (scored + verified)
- `referral_targets` (matched connections + LinkedIn people-search URLs)
- `tailored_ats_resume` (Jake's-Resume X-Y-Z / KPI bullets + ATS score)
- `outreach_draft` (pending human approval; never auto-sent)

## 2. Modular Endpoints
- `POST /api/v1/resumes/upload` — Upload PDF/DOCX resume
- `POST /api/v1/jobs/discover` — Sweep Workday, Greenhouse, Lever, Ashby, Freshly-Funded Radar, Unstop, Instahyre, Internshala
- `POST /api/v1/resumes/tailor` — Tailor ATS resume for a specific job/JD
- `POST /api/v1/resumes/tailor/export` — Export `docx` or `pdf`
- `POST /api/v1/referrals/find-by-link` — Extract company/role from job URL & match referrers
- `POST /api/v1/outreach/generate` & `PATCH /api/v1/outreach/{draft_id}` — Draft & edit outreach
- `POST /api/v1/applications` & `POST /api/v1/applications/sync-emails` — Track applications & sync stages

## Guardrails
- Never fabricate skills, metrics, GPAs, or deadlines.
- Never auto-send emails/DMs or bypass login/CAPTCHA gates.
