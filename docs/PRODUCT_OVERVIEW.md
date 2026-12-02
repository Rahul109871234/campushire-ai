# CampusHire AI — Complete Product & Feature Documentation

> **Repository:** https://github.com/Rahul109871234/campushire-ai  
> **Live Stack:** FastAPI (Python) + Next.js 15 / React 19 / Tailwind CSS + Installable PWA + Chrome/Edge MV3 Extension + Agent-Ready REST API

CampusHire AI is an autonomous internship, early-stage startup, and entry-level job discovery, ATS resume tailoring, referral matching, and application tracking platform—built with strict **zero-fabrication** and **human-in-the-loop** guardrails.

---

## 1. Core Feature Inventory (Built & Verified)

### A. Resume Intelligence & Jake's-Resume ATS Tailor
- **PDF & DOCX Parsing:** Extracts structured skills, projects, education, CGPA, graduation year, and links from uploaded resumes without fabricating missing fields.
- **Deep-Context ATS Resume Tailor (`POST /api/v1/resumes/tailor`):**
  - Uses **Jake's Resume** single-column, zero-table ATS layout + **Google X-Y-Z Impact** structure (*Action + Engineering How/Stack + Verified KPI/Performance Metric*).
  - Audits existing project metrics (`extracted_kpis`) and flags unquantified projects (`kpi_prompt`) instead of inventing fake numbers.
  - Supports **Sarvam AI LLM** + **NVIDIA CUDA GPU** acceleration (with deterministic CPU fallback).
  - Exports selectable-text **ATS PDF** and **ATS DOCX** (`POST /api/v1/resumes/tailor/export`).

### B. Multi-Source Job & Startup Discovery + Scam Verification
- **Live Discovery Connectors (`JobDiscoveryAgent` & `StartupDiscoveryAgent`):**
  - **Freshly-Funded Startups Radar:** Pulls Seed / Series A / YC (`2025–2027`) startups and `India / APAC` + `Worldwide / Anywhere` roles, excluding `US Work Auth Only`, checking `link_health.json` to skip broken URLs, and surfacing **`True Founding`**, **`VC Backers`**, **`Salary / Stipend Disclosed`**, and **`OSS PR Backdoor`** GitHub links.
  - **Day-0 India Funding Signals:** Pulls `Inc42` RSS funding announcements + YC directory.
  - **ATS & Indian Campus Boards:** Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Instahyre, Internshala, Unstop, Remotive, and official career pages, refreshed via a **6-hour background auto-sync**.
- **Verification & Fraud Guardrails (`VerificationAgent`):** Classifies every role as `Verified`, `Listed`, `Unverified`, or `Expired`, flagging payment scams, consumer free-mail recruiters, and expired deadlines.

### C. Explainable Job Matching & Equity Red-Flag Simulator
- **Multi-Factor Semantic + Rule Scoring:** Configurable weights (Skills `30%`, Projects `25%`, Role `20%`, Eligibility `15%`, Location `10%`) with transparent match reasons and missing-skill gap lists.
- **Interactive Startup Equity Red-Flag & Dilution Simulator:** Models Seed / Series A–C dilution, flags the **90-day post-termination exercise trap**, and checks **double-trigger acceleration** before students sign an offer.

### D. Smart Referral Finder & Approval-Gated Outreach Copilot
- **LinkedIn CSV / ZIP Export Import:** Imports a student's own LinkedIn Connections export locally (zero private scraping), categorizes contacts (`Founder / Co-founder`, `CTO / Engineering Head`, `Engineering Manager`, `Alumni`, `Technical Recruiter`), and maps warm contacts to open jobs.
- **Smart Job Link -> Referrer Search (`POST /api/v1/referrals/find-by-link`):** Paste any job URL (Workday, Greenhouse, Lever, Ashby, etc.) to extract company/role and surface matching warm connections + targeted LinkedIn people-search links.
- **Outreach Copilot + Inline Draft Editor (`PATCH /api/v1/outreach/{draft_id}`):** Drafts recruiter emails, founder outreach, referral requests, and PR-backdoor notes; users can edit subject/body inline and must explicitly approve before sending.
- **One-Click `Tailor + Outreach`:** Tailors the ATS resume and drafts founder/recruiter outreach for a role in a single click.

### E. Application Tracker, Browser Extension & Read-Only Email Sync
- **Pipeline Tracker:** Tracks stages (`Saved` → `Applied` → `Online Assessment` → `Technical Interview` → `HR / Final Round` → `Offer` / `Rejected`) with automatic 5-day follow-up reminders.
- **Chrome / Edge MV3 Auto-Tracker Extension (`browser-extension/`):** Automatically detects submissions on Workday, Greenhouse, Lever, Ashby, LinkedIn, Internshala, and Unstop and logs them to CampusHire AI.
- **Read-Only Email Status Sync (`POST /api/v1/applications/sync-emails`):** Parses pasted email updates or read-only IMAP inbox notifications (never sends email) to auto-advance application stages.

### F. AI-Agent Plug-and-Play API & Installable App (PWA)
- **External AI Agent Integration:**
  - `GET /llms.txt` — LLM-readable API integration guide
  - `GET /api/v1/agent/manifest` — Structured tool manifest + OpenAPI (`/openapi.json`)
  - `POST /api/v1/agent/run` — Single-call pipeline returning matched jobs, warm referrers, Jake's-Resume ATS tailored output, and an outreach draft
  - Optional `X-API-Key` guard (`CAMPUSHIRE_API_KEY`) + drop-in [`SKILL.md`](../SKILL.md)
- **Installable PWA + Cloud Deploy Blueprint:** Works as an installable standalone app on Android, iOS, Windows, and macOS (`manifest.webmanifest`, `sw.js`) with 1-click [`render.yaml`](../render.yaml) backend + Vercel frontend deployment.

---

## 2. How to Pitch / Share This

### For a Mutual Collaborator (Co-Builder / Developer)
> "We built **CampusHire AI** (`github.com/Rahul109871234/campushire-ai`) — an open-source, full-stack career & startup-hiring platform (FastAPI + Next.js 15 PWA + Chrome MV3 extension + Agent REST API). It pulls live roles from Workday, Greenhouse, Lever, Ashby, Unstop, Instahyre, Internshala, and Freshly-Funded Startups Radar (with dead-link health checks, Inc42 Day-0 funding RSS, and OSS PR backdoors), matches them semantically against uploaded PDF/DOCX resumes, tailors Jake's-Resume X-Y-Z ATS resumes without fabricating metrics, finds warm referrers from your own LinkedIn CSV/ZIP export, tracks applications via a browser extension + read-only email sync, and exposes `/llms.txt` + `/api/v1/agent/run` so any AI agent can plug right in. We're looking to collaborate on scaling deployment, adding inline KPI editing, and expanding campus/startup adoption."

### For a Startup Founder / Hiring Lead
> "Most early-stage startups get flooded with 1,500+ generic LinkedIn applications, while strong builders get buried. **CampusHire AI** surfaces freshly-funded Seed/Series A startups (`Team <= 30`, `OSS Repo` backdoors, `True Founding` roles) directly to pre-vetted engineering students based on verified project & stack alignment—never fake skills—and helps candidates reach out thoughtfully (e.g., via a real OSS PR or concise project-backed note) while letting them evaluate equity terms transparently. No automated spam, no scraping behind logins—just higher-signal early-career engineering matches."
