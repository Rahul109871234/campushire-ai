# CampusHire AI — Database Schema

Designed for **PostgreSQL 16** in production (native `pgvector` SQL ANN index: **Planned**), with automatic portable compilation for **SQLite** in zero-config local development and CI tests. Current 384-d cosine similarity scoring runs in-process in Python (`core/llm.py`).

## Entity Relationship Overview

```mermaid
erDiagram
    STUDENTS ||--o{ RESUMES : uploads
    RESUMES ||--o{ JOB_MATCHES : evaluated_against
    JOBS ||--o{ JOB_MATCHES : matched_to
    JOBS ||--o{ JOB_VERIFICATIONS : audited_by
    STARTUPS ||--o{ JOBS : offers
    STUDENTS ||--o{ LINKEDIN_CONNECTIONS : imports
    LINKEDIN_CONNECTIONS ||--o{ REFERRAL_MATCHES : ranks
    STUDENTS ||--o{ OUTREACH_DRAFTS : reviews
    STUDENTS ||--o{ APPLICATIONS : tracks
    STUDENTS ||--o{ COMMUNITY_POSTS : shares
```

---

## Tables

### 1. `students` (Phase 1 & 6)
| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | UUID / String(36) PK | Unique student ID |
| `full_name` | String(200) | e.g., Aarav Sharma (synthetic demo fixture) |
| `email` | String(255) UNIQUE NULLABLE | Private login identifier; never exposed publicly |
| `password_hash` | String(255) | PBKDF2-SHA256 salted hash (`security.py`) |
| `role` | String(40) | `student` or `placement_officer` |
| `dpdp_consent_given` | Boolean DEFAULT False | Explicit DPDP Act 2023 processing consent |
| `dpdp_consent_at` | DateTime(TZ) NULLABLE | UTC timestamp of consent confirmation |
| `college` | String(255) | e.g., PDPM IIITDM Jabalpur |
| `degree` | String(100) | e.g., B.Tech |
| `branch` | String(120) | e.g., Computer Science and Engineering |
| `graduation_year` | Integer NULLABLE | e.g., 2027 |
| `preferred_locations` | JSON | `["Bengaluru", "Hyderabad", "Pune", "Remote India"]` |
| `preferred_roles` | JSON | Target role categories |
| `opt_in_community_share` | Boolean DEFAULT False | Opt-in privacy consent |
| `created_at` | DateTime(TZ) | UTC timestamp |

### 2. `resumes` (Phase 1)
| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | UUID / String(36) PK | Unique resume ID |
| `student_id` | FK -> `students.id` | Owner |
| `filename` | String(255) | Original uploaded filename |
| `file_type` | String(20) | `pdf`, `docx`, `txt` |
| `raw_text` | Text | Extracted raw resume text |
| `structured_profile` | JSON | Languages, frameworks, projects, certs, availability |
| `embedding_vector` | JSON | 384-d semantic representation (in-process cosine scoring; SQL `pgvector`: Planned) |
| `parser_warnings` | JSON | Missing fields / low-confidence flags |
| `created_at` | DateTime(TZ) | Parse timestamp |

### 3. `startups` (Phase 4)
| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | UUID / String(36) PK | Startup ID |
| `name` | String(200) | Company name |
| `website` | String(500) | Official domain |
| `city` | String(100) | Bengaluru, Hyderabad, etc. |
| `sector` | String(120) | AI, SaaS, FinTech, DeepTech, DevTools, HealthTech |
| `product_description` | Text | Public summary |
| `founders` | JSON | Public founder names & roles |
| `engineering_leadership` | JSON | CTO / VP Eng names if public |
| `careers_url` | String(500) NULLABLE | Public careers page |
| `public_recruiting_contact` | String(255) NULLABLE | Only if publicly listed |

### 4. `jobs` (Phase 2)
| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | UUID / String(36) PK | Job ID |
| `dedup_hash` | String(64) UNIQUE | Normalized `(company, title, location, application_url)` hash |
| `startup_id` | FK -> `startups.id` NULLABLE | Linked startup if known |
| `title` | String(255) | Role title |
| `role_category` | String(120) | Mapped target role enum |
| `company_name` | String(200) | Employer identity |
| `company_domain` | String(255) NULLABLE | Verified domain |
| `location` | String(150) | Target city / Remote India |
| `is_remote_india` | Boolean | Remote flag |
| `employment_type` | String(60) | `Internship`, `Full-Time Entry` |
| `internship_duration` | String(80) NULLABLE | e.g., `2-6 months` if published |
| `stipend_text` | String(120) NULLABLE | Exact published stipend or `null` |
| `eligibility_criteria` | Text NULLABLE | Graduation year / degree requirements |
| `eligible_grad_years` | JSON | Extracted allowed grad years |
| `required_skills` | JSON | Extracted technical skills |
| `description_text` | Text | Full source description |
| `application_deadline` | String(64) NULLABLE | Published deadline if any |
| `application_url` | String(1000) | Official application URL |
| `source_url` | String(1000) | Page/API URL where discovered |
| `source_platform` | String(80) | `greenhouse`, `lever`, `company_careers`, `wellfound`, `yc`, `incubator`, `seed` |
| `verification_status` | String(32) | `Verified`, `Listed`, `Unverified`, `Expired` |
| `verification_notes` | JSON | Audit details & fraud flags |
| `is_suspicious` | Boolean DEFAULT False | Payment request / fake recruiter flag |
| `discovered_at` | DateTime(TZ) | First seen timestamp |
| `last_verified_at` | DateTime(TZ) | Latest check timestamp |
| `embedding_vector` | JSON | 384-d semantic representation (SQL `pgvector` index: Planned) |

### 5. `job_verifications` (Phase 2)
Audit log of every verification run against a job (`job_id`, `status`, `http_status`, `checks_passed`, `fraud_flags`, `checked_url`, `verified_at`).

### 6. `job_matches` (Phase 3), `linkedin_connections` & `referrals` (Phase 4), `outreach_drafts` & `applications` (Phase 5), `community_posts` (Phase 6), `agent_runs` (Orchestrator Audit)
- `agent_runs`: Stores every orchestrator/agent execution (`id`, `agent_name`, `status`, `logs`, `source_references`, `duration_ms`, `created_at`).
