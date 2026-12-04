# CampusHire AI — System Architecture & Feature Overview

> **Repository:** https://github.com/Rahul109871234/campushire-ai  
> **Stack:** FastAPI (Python 3.13) · Next.js 15 / React 19 Installable PWA · SQLAlchemy (SQLite / PostgreSQL + pgvector) · Fernet AES/HMAC Vault · Chrome/Edge MV3 Extension · Agent-Ready REST API

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Client Layer (Zero Persistent PII)"]
        PWA["Next.js 15 Dashboard & PWA (sessionStorage 30m TTL Cache)"]
        EXT["Chrome / Edge MV3 Auto-Tracker Extension"]
        AGENT["External AI Agents (Claude / GPT / LangChain / Antigravity)"]
    end

    subgraph API["FastAPI Server & Security Boundary (/api/v1)"]
        AUTH["Optional X-API-Key Guard + Rate-Safe Proxy"]
        ROUTES["Versioned REST Routers + /llms.txt + /agent/manifest + /agent/run"]
        SCHED["6-Hour Background Auto-Sync Lifespan Loop"]
    end

    subgraph Agents["CentralOrchestrator & Specialized Agents"]
        A1["ResumeParserAgent (PDF/DOCX -> Structured JSON)"]
        A2["ResumeTailorAgent (Jake's Resume + XYZ/KPI + DOCX/PDF Export)"]
        A3["JobDiscoveryAgent (Workday, GH, Lever, Ashby, Unstop, Instahyre, Internshala, FF Radar)"]
        A4["StartupDiscoveryAgent (YC OSS, FF Radar, Inc42 Day-0 RSS)"]
        A5["VerificationAgent (link_health, Fraud, Payment-Scam & Expiry Audit)"]
        A6["JobMatchingAgent (30/25/20/15/10 Explainable Scoring)"]
        A7["ReferralMatchingAgent (Consent CSV/ZIP + Job-URL Lookup)"]
        A8["OutreachGenerationAgent (Approval-Gated + Inline Draft Editor)"]
        A9["ApplicationTrackingAgent + Read-Only IMAP/Text Email Sync + Interview Prep"]
    end

    subgraph Privacy["Zero-Training AI & Encrypted Data Vault"]
        LLM["Sarvam AI / OpenAI / Local CPU or NVIDIA CUDA (X-No-Training: true, store=false)"]
        SEC["security.py (Fernet AES-128-CBC + HMAC-SHA256 Field Encryption)"]
        DB["Encrypted SQLite (Dev) / Cloud PostgreSQL (Prod)"]
    end

    PWA --> API
    EXT --> API
    AGENT --> API
    ROUTES --> Agents
    SCHED --> A3 & A4
    A1 & A2 & A8 --> LLM
    Agents --> SEC
    SEC --> DB
```

---

## 2. How the Privacy & Storage Model Works

| Layer | Storage Mechanism | Data Policy |
|---|---|---|
| **Browser Client** | Ephemeral `window.sessionStorage` with 30-min TTL (`api.ts`) | Holds temporary UI filters/tab cache only; clears on tab close or 1-click purge. |
| **Server / Cloud Database** | SQLAlchemy `EncryptedText` & `EncryptedJSON` TypeDecorators (`core/security.py`) | Automatically encrypts `resumes.raw_text`, `resumes.structured_profile`, `outreach_drafts.body`, `applications.notes`, and `linkedin_connections.email` using **Fernet (AES-128-CBC + HMAC-SHA256)** at rest. |
| **AI Model Inference** | `SarvamChatProvider`, `OpenAIChatProvider`, Local Deterministic / CUDA Embeddings (`core/llm.py`) | Strict inference-only: sets `store=False` and `X-No-Training: true` / `X-Data-Retention: none`; user data is isolated per `student_id` and never used to train or fine-tune models. |
| **User Portability** | `GET /api/v1/privacy/status`, `/export-vault`, `DELETE /purge` | Users can inspect ciphertext encryption coverage, download their private JSON vault, or permanently delete their data at any time. |

---

## 3. Complete Feature Overview (By Module)

1. **Resume Intelligence & Standard ATS Tailor (`ResumeParserAgent`, `ResumeTailorAgent`):**
   - Extracts structured skills, projects, education, and GPAs from PDF/DOCX without inventing missing fields.
   - Formats tailored resumes using **Jake's Resume** single-column layout + **Google X-Y-Z Impact** bullets (*What was built + Engineering How + Verified KPI*), highlighting verified metrics and flagging unquantified projects (`kpi_prompt`).
   - Includes an **Inline Bullet / KPI Editor** in the UI preview before exporting clean **ATS DOCX** or **selectable-text PDF**.

2. **Autonomous Multi-Source Discovery & Verification (`JobDiscoveryAgent`, `StartupDiscoveryAgent`, `VerificationAgent`):**
   - Pulls live roles every 6 hours from **Workday**, **Greenhouse**, **Lever**, **Ashby**, **SmartRecruiters**, **Instahyre**, **Internshala**, **Unstop**, **Remotive**, **Inc42 Day-0 India funding RSS**, **YC Directory**, and **Freshly-Funded Startups Radar** (`startups_hub.json`).
   - Excludes `US Work Auth Only` postings (retaining `India / APAC` and `Worldwide-Remote`), drops broken links via `link_health.json`, and surfaces **`True Founding`**, **`VC Backers`**, **`Salary / Stipend Disclosed`**, and **`OSS PR Backdoor`** links.
   - Flags payment scams, free-mail recruiter mismatches, and expired deadlines (`Verified`, `Listed`, `Unverified`, `Expired`).

3. **Explainable Matching, Startup Equity Simulator & Interview Prep:**
   - Scores matches on **Skills (30%)**, **Projects (25%)**, **Role (20%)**, **Eligibility (15%)**, and **Location (10%)**.
   - **Equity Red-Flag & Dilution Simulator:** Models Seed / Series A–C dilution, flags the **90-day post-termination exercise trap**, and checks **double-trigger acceleration**.
   - **Role-Specific Interview Prep (`POST /api/v1/interview/prep`):** Generates project-defense questions grounded in the student's actual resume projects, missing-skill gaps, and startup vs. MNC round breakdowns.

4. **Referral Network, Outreach Copilot & Automated Application Tracker:**
   - Consent-based LinkedIn CSV/ZIP export import (zero private scraping) + **Smart Job URL -> Referrer Lookup** (`POST /api/v1/referrals/find-by-link`).
   - Editable, **approval-gated Outreach Copilot** + 1-click **`Tailor + Outreach`**.
   - **Chrome/Edge MV3 Auto-Tracker Extension** + **Read-Only IMAP/Text Email Status Sync** advancing stages with 5-day follow-up reminders.

5. **Plug-and-Play External AI Agent API & Installable PWA:**
   - Exposes `/llms.txt`, `/openapi.json`, `/api/v1/agent/manifest`, `POST /api/v1/agent/run`, and `SKILL.md` (with optional `X-API-Key` auth).
   - Serves as an installable standalone **PWA** (`manifest.webmanifest`, `sw.js`) with **Render (`render.yaml`) + Vercel** deployment support.
