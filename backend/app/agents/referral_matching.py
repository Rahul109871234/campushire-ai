"""ReferralMatchingAgent: User-imported LinkedIn Connections CSV parser & scorer (Phase 4)."""
from __future__ import annotations

import csv
import io
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote_plus, urlparse

from app.agents.base import BaseAgent
from app.core.logging import structured_log
from app.schemas.contracts import AgentResult


CONNECTION_CATEGORIES = [
    "Founder / Co-founder",
    "CTO / Engineering Head",
    "Engineering Manager",
    "Software Engineer",
    "Technical Recruiter",
    "HR / Talent Acquisition",
    "Alumni",
    "Startup ecosystem contact",
]


def categorize_connection(position: str, company: str, relationship_context: str = "") -> tuple[str, float, float]:
    """Return (category, seniority_score, tech_dept_score) strictly from supplied CSV attributes."""
    pos = (position or "").lower()
    ctx = (relationship_context or "").lower()
    comp = (company or "").lower()

    if any(k in pos for k in ["co-founder", "cofounder", "founder"]):
        return "Founder / Co-founder", 95.0, 85.0
    if any(k in pos for k in ["cto", "chief technology", "vp engineering", "head of engineering", "vp of engineering"]):
        return "CTO / Engineering Head", 95.0, 100.0
    if any(k in pos for k in ["engineering manager", "eng manager", "tech lead", "staff engineer", "principal engineer"]):
        return "Engineering Manager", 88.0, 98.0
    if any(k in pos for k in ["technical recruiter", "tech recruiter", "university recruiter", "campus recruiter"]):
        return "Technical Recruiter", 75.0, 80.0
    if any(k in pos for k in ["talent acquisition", "hr", "human resources", "people partner", "people ops"]):
        return "HR / Talent Acquisition", 70.0, 50.0
    if any(k in pos for k in ["software engineer", "sde", "backend", "frontend", "full stack", "ml engineer", "ai engineer", "data scientist", "developer"]):
        return "Software Engineer", 72.0, 95.0
    if any(k in f"{pos} {ctx} {comp}" for k in ["iiitdm", "alumni", "jabalpur", "senior", "batchmate"]):
        return "Alumni", 75.0, 75.0
    if any(k in f"{pos} {comp}" for k in ["incubator", "t-hub", "nsrcel", "venture", "angel", "investor", "mentor"]):
        return "Startup ecosystem contact", 70.0, 55.0
    return "Startup ecosystem contact", 50.0, 40.0


def build_linkedin_person_search_url(full_name: str, company: str = "") -> str:
    """Build a reliable LinkedIn People search URL for a person + company."""
    query = " ".join(part.strip() for part in (full_name, company) if part and part.strip())
    return f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(query)}" if query else "https://www.linkedin.com/search/results/people/"


def normalize_linkedin_profile_url(raw_url: str, full_name: str = "", company: str = "") -> str:
    """Normalize a LinkedIn profile URL or fall back to a LinkedIn People search URL."""
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return build_linkedin_person_search_url(full_name, company)
    if not cleaned.startswith(("http://", "https://")):
        if "linkedin.com" in cleaned.lower():
            cleaned = "https://" + cleaned.lstrip("/")
        else:
            return build_linkedin_person_search_url(full_name, company)
    parsed = urlparse(cleaned)
    host = parsed.netloc.lower().split(":")[0]
    if not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        return build_linkedin_person_search_url(full_name, company)
    if parsed.scheme == "http":
        cleaned = "https://" + cleaned[len("http://"):]
    return cleaned


def parse_linkedin_connections_csv(csv_bytes: bytes) -> List[Dict[str, Any]]:
    """Parse standard LinkedIn Connections CSV exports without scraping private LinkedIn data."""
    text = csv_bytes.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    # LinkedIn CSV exports sometimes include 2-3 preamble Note lines before the header row
    header_idx = 0
    for idx, ln in enumerate(lines[:10]):
        if "first name" in ln.lower() and ("company" in ln.lower() or "position" in ln.lower()):
            header_idx = idx
            break

    trimmed = "\n".join(lines[header_idx:])
    reader = csv.DictReader(io.StringIO(trimmed))
    connections: List[Dict[str, Any]] = []
    for row in reader:
        norm_row = {str(k).strip().lower(): (v or "").strip() for k, v in row.items() if k}
        first = norm_row.get("first name", "")
        last = norm_row.get("last name", "")
        full_name = norm_row.get("name") or f"{first} {last}".strip()
        if not full_name:
            continue
        company = norm_row.get("company", "")
        position = norm_row.get("position") or norm_row.get("title") or ""
        raw_profile_url = norm_row.get("url") or norm_row.get("profile url") or norm_row.get("linkedin url") or ""
        profile_url = normalize_linkedin_profile_url(raw_profile_url, full_name, company)
        email = norm_row.get("email address") or norm_row.get("email") or None
        context = norm_row.get("relationship context") or norm_row.get("notes") or None
        cat, _, _ = categorize_connection(position, company, context or "")
        connections.append(
            {
                "full_name": full_name,
                "company": company,
                "position": position,
                "profile_url": profile_url,
                "email": email if email else None,
                "category": cat,
                "relationship_context": context,
            }
        )
    return connections


_CORP_SUFFIX_RE = re.compile(
    r"\b(?:corporation|corp|inc|incorporated|llc|llp|pvt|ltd|limited|technologies|technology|solutions|services|systems|labs|holdings|india|bangalore|bengaluru|hyderabad|pune|institute|r&d|research)\b",
    re.I,
)


def normalize_company_key(company_name: str) -> str:
    cleaned = _CORP_SUFFIX_RE.sub(" ", (company_name or "").lower())
    key = re.sub(r"[^a-z0-9]", "", cleaned)
    return key or re.sub(r"[^a-z0-9]", "", (company_name or "").lower())


class ReferralMatchingAgent(BaseAgent):
    """Matches student's imported connections against discovered target companies and roles."""

    agent_name = "ReferralMatchingAgent"

    def _execute(
        self,
        connections: List[Dict[str, Any]],
        target_jobs: List[Dict[str, Any]],
        target_startups: Optional[List[Dict[str, Any]]] = None,
    ) -> AgentResult:
        logs = [structured_log("referral_matching_started", connections=len(connections), jobs=len(target_jobs))]
        matches: List[Dict[str, Any]] = []

        company_job_map: Dict[str, List[Dict[str, Any]]] = {}
        for j in target_jobs:
            key = normalize_company_key(j.get("company_name") or "")
            if key:
                company_job_map.setdefault(key, []).append(j)
        startup_names = {
            normalize_company_key(s.get("name") or ""): s for s in (target_startups or [])
        }

        for conn in connections:
            comp_raw = conn.get("company") or ""
            comp_key = normalize_company_key(comp_raw)
            matched_jobs = company_job_map.get(comp_key, [])
            matched_startup = startup_names.get(comp_key)
            if not matched_startup and comp_key and len(comp_key) >= 4:
                for sk, st in startup_names.items():
                    if len(sk) >= 4 and (comp_key in sk or sk in comp_key):
                        matched_startup = st
                        break

            # Partial substring match when exact normalized key absent
            if not matched_jobs and comp_key and len(comp_key) >= 4:
                for k, jlist in company_job_map.items():
                    if comp_key in k or k in comp_key:
                        matched_jobs = jlist
                        break

            cat, seniority_score, tech_score = categorize_connection(
                conn.get("position", ""), comp_raw, conn.get("relationship_context") or ""
            )

            company_score = 100.0 if (matched_jobs or matched_startup) else 15.0
            role_score = 85.0 if matched_jobs else 40.0
            ctx = (conn.get("relationship_context") or "").lower()
            ctx_score = 95.0 if any(w in ctx for w in ["close", "alumni", "mentor", "project", "worked"]) else (60.0 if ctx else 35.0)

            relevance = round(
                company_score * 0.35
                + role_score * 0.20
                + seniority_score * 0.20
                + tech_score * 0.15
                + ctx_score * 0.10,
                2,
            )

            best_job = matched_jobs[0] if matched_jobs else None
            rationale = (
                f"{cat} at {comp_raw or 'Unknown Company'}"
                + (f" — active role match: {best_job['title']}" if best_job else " — no current tracked opening matched")
            )

            matches.append(
                {
                    "connection_id": conn["id"],
                    "company_name": comp_raw or "Unspecified",
                    "job_id": best_job["id"] if best_job else None,
                    "relevance_score": relevance,
                    "score_breakdown": {
                        "company_match": company_score,
                        "role_relevance": role_score,
                        "seniority": seniority_score,
                        "technical_department": tech_score,
                        "relationship_context": ctx_score,
                    },
                    "rationale": rationale,
                }
            )

        matches.sort(key=lambda m: m["relevance_score"], reverse=True)
        logs.append(structured_log("referral_matching_completed", matches_count=len(matches)))
        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={"referral_matches": matches},
            logs=logs,
            source_references=["user_imported_linkedin_connections_csv"],
        )


def extract_job_context_from_url(job_url: str) -> Dict[str, Optional[str]]:
    """Extract target company, role hint, and external job ID from common job URLs."""
    raw = (job_url or "").strip()
    if not raw:
        return {"company": None, "role": None, "linkedin_job_id": None, "domain": None}
    if not raw.startswith(("http://", "https://")) and "." in raw:
        raw = "https://" + raw
    parsed = urlparse(raw)
    host = parsed.netloc.lower().split(":")[0]
    host = host[4:] if host.startswith("www.") else host
    parts = [p for p in parsed.path.split("/") if p]

    company: Optional[str] = None
    role: Optional[str] = None
    li_id: Optional[str] = None

    if "linkedin.com" in host:
        m_id = re.search(r"/jobs/view/(?:[^/]*?-)?(\d+)", parsed.path)
        if m_id:
            li_id = m_id.group(1)
        m_slug = re.search(r"/jobs/view/([a-z0-9\-]+)-at-([a-z0-9\-]+)-\d+", parsed.path, re.I)
        if m_slug:
            role = m_slug.group(1).replace("-", " ").title()
            company = m_slug.group(2).replace("-", " ").title()
    elif "greenhouse.io" in host and parts:
        company = parts[0].replace("-", " ").title()
    elif "lever.co" in host and parts:
        company = parts[0].replace("-", " ").title()
    elif "ashbyhq.com" in host and parts:
        company = parts[0].replace("-", " ").title()
    elif "smartrecruiters.com" in host and parts:
        company = parts[0].replace("-", " ").title()
    elif "myworkdayjobs.com" in host:
        company = host.split(".")[0].replace("-", " ").title()
    elif "instahyre.com" in host and parts:
        m_ih = re.search(r"job-\d+-(.+?)-at-([a-z0-9\-]+?)(?:-[a-z]+)?/?$", parsed.path, re.I)
        if m_ih:
            role = m_ih.group(1).replace("-", " ").title()
            company = m_ih.group(2).replace("-", " ").title()
    elif "internshala.com" in host and parts:
        m_is = re.search(r"detail/(.+?)-at-([a-z0-9\-]+?)\d*/?$", parsed.path, re.I)
        if m_is:
            role = m_is.group(1).replace("-", " ").title()
            company = m_is.group(2).replace("-", " ").title()
    elif host:
        root = host.split(".")[0]
        if root not in ("jobs", "careers", "apply", "boards"):
            company = root.replace("-", " ").title()
        elif len(host.split(".")) >= 2:
            company = host.split(".")[1].replace("-", " ").title()

    return {"company": company, "role": role, "linkedin_job_id": li_id, "domain": host or None}


def build_linkedin_people_search_links(company_name: str, role_title: Optional[str] = None) -> List[Dict[str, str]]:
    """Build targeted LinkedIn People Search URLs (opens directly in user's browser)."""
    comp = (company_name or "").strip()
    if not comp:
        return []
    role_hint = ""
    if role_title:
        clean_words = [w for w in re.split(r"[^A-Za-z0-9+#]+", role_title) if len(w) >= 3 and w.lower() not in ("intern", "internship", "engineer", "developer", "india")]
        if clean_words:
            role_hint = " " + " ".join(clean_words[:2])

    queries = [
        (
            "IIITDM Jabalpur Alumni",
            f"IIITDM Jabalpur {comp}",
            "Alumni from your institute are the most responsive to referral requests.",
        ),
        (
            "Software / AI Engineers",
            f"{comp} Software Engineer{role_hint}".strip(),
            "IC engineers can submit quick employee referrals for open roles.",
        ),
        (
            "Engineering Managers / Tech Leads",
            f"{comp} Engineering Manager",
            "Hiring managers and team leads have direct visibility into team intern headcount.",
        ),
        (
            "Technical & University Recruiters",
            f"{comp} Technical Recruiter OR University Recruiter",
            "Recruiters coordinate intern screening and university pipelines.",
        ),
    ]
    return [
        {
            "label": label,
            "query": q,
            "why": why,
            "url": f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(q)}",
        }
        for label, q, why in queries
    ]


def score_referral_willingness(category: str, position: str, role_title: Optional[str], is_own_connection: bool) -> tuple[float, str]:
    """Rank contacts by likelihood of giving an employee referral for a specific job."""
    pos_low = (position or "").lower()
    role_low = (role_title or "").lower()

    base = {
        "Alumni": 92.0,
        "Engineering Manager": 90.0,
        "Software Engineer": 88.0,
        "Technical Recruiter": 82.0,
        "Founder / Co-founder": 78.0,
        "CTO / Engineering Head": 76.0,
        "HR / Talent Acquisition": 70.0,
        "Startup ecosystem contact": 55.0,
    }.get(category, 60.0)

    reasons: List[str] = []
    if category == "Alumni":
        reasons.append("IIITDMJ Alumni (highest referral willingness)")
    elif category == "Software Engineer":
        reasons.append("IC Engineer (employee referral portal access)")
    elif category == "Engineering Manager":
        reasons.append("Engineering Lead (team hiring authority)")
    elif category == "Technical Recruiter":
        reasons.append("Technical Recruiter (direct shortlist screening)")
    elif category in ("Founder / Co-founder", "CTO / Engineering Head"):
        reasons.append("Startup Leadership (direct hiring decision)")

    # Boost for department/skill alignment with requested role
    role_tokens = {w for w in re.split(r"[^a-z0-9]+", role_low) if len(w) >= 3 and w not in ("intern", "internship", "engineer")}
    if role_tokens and any(tok in pos_low for tok in role_tokens):
        base = min(99.0, base + 7.0)
        reasons.append("Role/department alignment")

    if is_own_connection:
        base = min(99.0, base + 3.0)
        reasons.append("1st-degree LinkedIn connection")
    else:
        reasons.append("IIITDMJ peer network contact")

    return round(base, 1), " • ".join(reasons)
