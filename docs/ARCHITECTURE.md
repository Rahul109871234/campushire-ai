# CampusHire AI — System Architecture

## 1. High-Level Topology

```mermaid
flowchart LR
    UI["Next.js Dashboard (TS + Tailwind)"] --> API["FastAPI REST API (/api/v1)"]
    API --> ORCH["Central Agent Orchestrator"]
    API --> DB["PostgreSQL + pgvector (SQLite in local dev)"]
    API --> REDIS["Redis Cache / Celery Broker"]
    REDIS --> WORKER["Celery Background Workers"]
    WORKER --> ORCH

    ORCH --> A1["1. ResumeParserAgent"]
    ORCH --> A2["2. JobDiscoveryAgent"]
    ORCH --> A3["3. StartupDiscoveryAgent"]
    ORCH --> A4["4. JobMatchingAgent"]
    ORCH --> A5["5. ReferralMatchingAgent"]
    ORCH --> A6["6. OutreachGenerationAgent"]
    ORCH --> A7["7. VerificationAgent"]
    ORCH --> A8["8. ApplicationTrackingAgent"]

    A1 & A4 & A6 --> LLM["LLM & Embedding Abstraction Layer"]
```

---

## 2. Multi-Agent Contract

Every agent inherits from `BaseAgent` (`backend/app/agents/base.py`) and returns a standardized `AgentResult`:

- `agent_name`: Identifier of the agent.
- `status`: `success | partial | failed`.
- `data`: Typed, schema-validated payload.
- `logs`: Timestamped structured execution trace.
- `source_references`: Exact URLs, file names, or API endpoints consulted.
- `warnings`: Missing fields, rate-limit pauses, or verification flags.
- `duration_ms`: Execution latency.

Retry logic (`max_retries`, exponential backoff) and graceful degradation are built into `BaseAgent.run_with_retry()`.

---

## 3. Core Modules

### A. Resume Intelligence Engine (`ResumeParserAgent`)
- **Inputs**: PDF (`pypdfium2`), DOCX (`python-docx`), or UTF-8 plain text.
- **Extraction**: Section-aware deterministic parser + optional LLM enrichment (strictly constrained to extracted document text—never hallucinating skills or dates).
- **Extracted Fields**: Student name (if present), institution, degree, branch, graduation year, CGPA (only if explicitly stated), programming languages, frameworks/tools, domains (ML, NLP, Distributed Systems, Embedded, VLSI, etc.), projects, work/research experience, achievements, certifications, preferred locations, availability & duration.
- **Embeddings**: Generates normalized dense semantic vectors via `EmbeddingService` (pluggable OpenAI / local hash-projection n-gram embedding fallback so semantic search works completely offline).

### B. Autonomous Job Discovery Agent (`JobDiscoveryAgent`)
- **Permitted Adapters**:
  1. **Greenhouse Adapter**: Public JSON board API (`https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`).
  2. **Lever Adapter**: Public postings JSON API (`https://api.lever.co/v0/postings/{company}?mode=json`).
  3. **Official Career Page / RSS Adapter**: Robots-compliant HTML & JSON-LD (`JobPosting` schema.org) extractor.
  4. **Search Discovery Adapter**: DuckDuckGo (`ddgs`) permitted web discovery across Indian tech hubs & startup incubators (T-Hub, NSRCEL, C-CAMP, TiE, YC directory).
  5. **Curated Seed Dataset**: Verified Indian startup & research internship registry for Bengaluru, Hyderabad, Pune, Mumbai, Delhi NCR, and Remote India.
- **Strict Non-Invention**: Fields not published at the source (such as `stipend_text` or `application_deadline`) stay `null`.

### C. Opportunity Verification Agent (`VerificationAgent`)
Classifies every discovered role before presentation:
- **`Verified`**: Confirmed directly on official company careers page or official ATS board (`boards.greenhouse.io`, `jobs.lever.co`, official company domain) with active HTTP 200 and non-expired status.
- **`Listed`**: Found on a credible third-party board/directory (e.g., Wellfound, Internshala, Naukri, YC directory) without direct employer ATS confirmation yet.
- **`Unverified`**: Missing clear employer identity, broken/blocked application URL, or conflicting metadata.
- **`Expired`**: Explicit closed/archived markers (`no longer accepting`, HTTP 404/410) or passed `application_deadline`.
- **Fraud & Anomaly Checks**: Flags suspicious payment requests ("registration fee", "security deposit", "training fee", "pay to apply"), personal free-email recruiter mismatches (`@gmail.com` claiming to be a major MNC), and fuzzy/exact duplicates.

### D. AI Job Matching Engine (`JobMatchingAgent`)
Configurable weighted rubric (default):
- Technical skill alignment: **30%**
- Project relevance: **25%**
- Role alignment: **20%**
- Graduation year & eligibility: **15%**
- Location & availability: **10%**
Outputs transparent factor scores, why the student matches, missing skills, eligibility concerns, recommended prep, and priority (`High | Medium | Low`). Never claims hiring probability.

---

## 4. 12-Step Orchestration Workflow

1. Student uploads resume (PDF/DOCX) -> 2. `ResumeParserAgent` extracts structured JSON & embeddings -> 3. `JobDiscoveryAgent` pulls candidate roles across approved sources -> 4. Deduplicate & drop stale entries -> 5. `VerificationAgent` audits employer authenticity, payment scams, and deadlines -> 6. `JobMatchingAgent` scores against profile -> 7. Rank recommendations -> 8. `StartupDiscoveryAgent` & `ReferralMatchingAgent` map contacts/connections -> 9. `OutreachGenerationAgent` prepares reviewable drafts -> 10. Dashboard presents verified recommendations -> 11. Student explicitly approves applications/messages -> 12. `ApplicationTrackingAgent` records status & follow-up reminders.
