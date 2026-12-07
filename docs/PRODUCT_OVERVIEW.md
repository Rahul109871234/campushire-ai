# CampusHire AI — Complete Product & Feature Documentation

> **Target Reader:** College placement officers, startup partners, and product reviewers.  
> **Repository:** https://github.com/Rahul109871234/campushire-ai  
> **Live Stack:** FastAPI (Python 3.13) + Next.js 16 / React 19 / Tailwind CSS + Installable PWA + Chrome/Edge MV3 Extension + Agent-Ready REST API  
> **License:** Proprietary — All Rights Reserved ([LICENSE](../LICENSE))

CampusHire AI is an autonomous internship, early-stage startup, and entry-level job discovery, ATS resume tailoring, referral matching, and application tracking platform—built with strict **zero-fabrication**, **DPDP Act 2023 privacy/ownership**, and **human-in-the-loop** guardrails.

---

## Who Pays (Business Model)
- **Colleges:** Annual subscription for the college Placement Cell Dashboard (tracking cohort applications & verified offers — *Dashboard Portal: Planned for next pilot*).
- **Startups & Companies:** Fee to post verified roles or request matched student shortlists (*Employer Portal: Planned*).
- **Students:** Always free.

---

## 1. Core Feature Inventory (Built & Verified)

### A. Security, Auth & DPDP Act 2023 Vault (`Built & Tested`)
- **JWT Login & BOLA Ownership:** All student records (`resumes`, `applications`, `outreach_drafts`, `linkedin_connections`) require Bearer authentication and restrict access to the signed-in owner (`403` cross-user block).
- **DPDP Consent & Right to Erasure:** Explicit DPDP Act 2023 consent gate on account registration, synthetic demo mode, and resume upload, paired with an owner-only **`Delete My Data & Account (DPDP)`** button (`DELETE /api/v1/privacy/purge`).
- **SSRF & Upload Guardrails:** External URL verification blocks loopback/private/metadata IPs and arbitrary redirects, enforces a known-job-host allowlist + `15/min` rate limit on `verify-payload`, and caps resume/ZIP uploads at **5 MB** with ZIP path-traversal and decompression-bomb checks.
- *(Note: Placement Cell Cohort Dashboard, Startup Employer Portal, SQL `pgvector` indexing, and Celery background worker queues are **Planned** and not yet active.)*

### B. Resume Intelligence & Jake's-Resume ATS Tailor
- **PDF & DOCX Parsing:** Extracts structured skills, projects, education, CGPA, graduation year, and links from uploaded resumes without fabricating missing fields.
- **Deep-Context ATS Resume Tailor (`POST /api/v1/resumes/tailor`):**
  - Uses **Jake's Resume** single-column, zero-table ATS layout + **Google X-Y-Z Impact** structure (*Action + Engineering How/Stack + Verified KPI/Performance Metric*).
  - Audits existing project metrics (`extracted_kpis`) and flags unquantified projects (`kpi_prompt`) instead of inventing fake numbers.
  - Supports **Sarvam AI LLM** + **NVIDIA CUDA GPU** acceleration (with deterministic CPU fallback).
  - Exports selectable-text **ATS PDF** and **ATS DOCX** (`POST /api/v1/resumes/tailor/export`).

### C. Multi-Source Job & Startup Discovery + Scam Verification
- **Live Discovery Connectors (`JobDiscoveryAgent` & `StartupDiscoveryAgent`):**
  - **Freshly-Funded Startups Radar:** Pulls Seed / Series A / YC (`2025–2027`) startups and `India / APAC` + `Worldwide / Anywhere` roles, excluding `US Work Auth Only`, checking `link_health.json` to skip broken URLs, and surfacing **`True Founding`**, **`VC Backers`**, **`Salary / Stipend Disclosed`**, and **`OSS PR Backdoor`** GitHub links.
  - **Day-0 India Funding Signals:** Pulls `Inc42` RSS funding announcements + YC directory.
  - **ATS & Indian Campus Boards:** Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Instahyre, Internshala, Unstop, Remotive, and official career pages, refreshed via a **6-hour background auto-sync**.
- **Verification & Fraud Guardrails (`VerificationAgent`):** Classifies every role as `Verified`, `Listed`, `Unverified`, or `Expired`, flagging payment scams, consumer free-mail recruiters, and expired deadlines.

### D. Explainable Job Matching & Equity Red-Flag Simulator
- **Multi-Factor Semantic + Rule Scoring:** Configurable weights (Skills `30%`, Projects `25%`, Role `20%`, Eligibility `15%`, Location `10%`) with transparent match reasons and missing-skill gap lists.
- **Interactive Startup Equity Red-Flag & Dilution Simulator:** Models Seed / Series A–C dilution, flags the **90-day post-termination exercise trap**, and checks **double-trigger acceleration** before students sign an offer.

### E. Smart Referral Finder & Approval-Gated Outreach Copilot
- **LinkedIn CSV / ZIP Export Import:** Imports a student's own LinkedIn Connections export locally (zero private scraping), categorizes contacts (`Founder / Co-founder`, `CTO / Engineering Head`, `Engineering Manager`, `Alumni`, `Technical Recruiter`), and maps warm contacts to open jobs.
- **Smart Job Link -> Referrer Search (`POST /api/v1/referrals/find-by-link`):** Paste any job URL (Workday, Greenhouse, Lever, Ashby, etc.) to extract company/role and surface matching warm connections + targeted LinkedIn people-search links.
- **Outreach Copilot + Inline Draft Editor (`PATCH /api/v1/outreach/{draft_id}`):** Drafts recruiter emails, founder outreach, referral requests, and PR-backdoor notes; users can edit subject/body inline and must explicitly approve before sending.
- **One-Click `Tailor + Outreach`:** Tailors the ATS resume and drafts founder/recruiter outreach for a role in a single click.

### F. Application Tracker, Browser Extension & Read-Only Email Sync
- **Pipeline Tracker:** Tracks stages (`Saved` → `Applied` → `Online Assessment` → `Technical Interview` → `HR / Final Round` → `Offer` / `Rejected`) with automatic 5-day follow-up reminders.
- **Chrome / Edge MV3 Auto-Tracker Extension (`browser-extension/`):** Automatically detects submissions on Workday, Greenhouse, Lever, Ashby, LinkedIn, Internshala, and Unstop and logs them to CampusHire AI.
- **Read-Only Email Status Sync (`POST /api/v1/applications/sync-emails`):** Parses pasted email updates or read-only IMAP inbox notifications (never sends email) to auto-advance application stages.

### G. AI-Agent Plug-and-Play API & Installable App (PWA)
- **External AI Agent Integration:**
  - `GET /llms.txt` — LLM-readable API integration guide
  - `GET /api/v1/agent/manifest` — Structured tool manifest + OpenAPI (`/openapi.json`)
  - `POST /api/v1/agent/run` — Single-call pipeline returning matched jobs, warm referrers, Jake's-Resume ATS tailored output, and an outreach draft
  - Mandatory Bearer JWT auth + optional `X-API-Key` guard (`CAMPUSHIRE_API_KEY`) + drop-in [`SKILL.md`](../SKILL.md)
- **Installable PWA + Cloud Deploy Blueprint:** Works as an installable standalone app on Android, iOS, Windows, and macOS (`manifest.webmanifest`, `sw.js`) with 1-click [`render.yaml`](../render.yaml) backend + Vercel frontend deployment.

---

