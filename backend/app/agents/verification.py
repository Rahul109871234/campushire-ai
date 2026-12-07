"""VerificationAgent: Audits opportunity legitimacy, expiry, payment scams, and source identity."""
from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import requests

from app.agents.base import BaseAgent
from app.core.config import settings
from app.core.logging import structured_log
from app.core.security import validate_safe_external_url
from app.schemas.contracts import AgentResult


OFFICIAL_ATS_HOSTS = (
    "boards.greenhouse.io",
    "boards-api.greenhouse.io",
    "jobs.lever.co",
    "api.lever.co",
    "jobs.ashbyhq.com",
    "api.ashbyhq.com",
    "jobs.smartrecruiters.com",
    "api.smartrecruiters.com",
    "myworkdayjobs.com",
    "careers.",
    "jobs.",
)

CREDIBLE_THIRD_PARTY_HOSTS = (
    "wellfound.com",
    "ycombinator.com",
    "internshala.com",
    "instahyre.com",
    "unstop.com",
    "naukri.com",
    "linkedin.com",
    "remotive.com",
    "arbeitnow.com",
    "t-hub.co",
    "nsrcel.org",
    "c-camp.res.in",
    "tie.org",
)

PAYMENT_SCAM_PATTERNS = [
    re.compile(r"\b(?:registration\s+fee|security\s+deposit|training\s+fee|certificate\s+fee|application\s+fee)\b", re.I),
    re.compile(r"\b(?:pay\s+(?:rs\.?|₹|\$)\s*\d+|refundable\s+deposit\s+for\s+internship|upfront\s+payment)\b", re.I),
    re.compile(r"\b(?:paid\s+training\s+mandatory\s+before\s+offer|fee\s+for\s+offer\s+letter)\b", re.I),
]

EXPIRED_PATTERNS = [
    re.compile(r"\b(?:no\s+longer\s+accepting\s+applications|position\s+(?:has\s+been\s+)?closed|job\s+is\s+expired|applications?\s+closed|filled)\b", re.I),
]

FREE_EMAIL_DOMAINS = ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "rediffmail.com")


def _extract_host(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower().split(":")[0]
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def _parse_deadline(deadline_str: Optional[str]) -> Optional[date]:
    if not deadline_str:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(deadline_str.strip(), fmt).date()
        except ValueError:
            continue
    return None


class VerificationAgent(BaseAgent):
    """Classifies opportunities as Verified, Listed, Unverified, or Expired with fraud detection."""

    agent_name = "VerificationAgent"

    def _execute(
        self,
        job_payload: Dict[str, Any],
        check_live_url: bool = False,
    ) -> AgentResult:
        title = (job_payload.get("title") or "").strip()
        company = (job_payload.get("company_name") or "").strip()
        desc = (job_payload.get("description_text") or "").strip()
        app_url = (job_payload.get("application_url") or "").strip()
        source_url = (job_payload.get("source_url") or "").strip()
        platform = (job_payload.get("source_platform") or "").strip().lower()
        deadline_str = job_payload.get("application_deadline")
        recruiter_email = (job_payload.get("recruiter_email") or "").strip().lower()

        logs = [structured_log("verification_started", company=company, title=title, app_url=app_url)]
        checks_passed: List[str] = []
        fraud_flags: List[str] = []
        notes: List[str] = []

        app_host = _extract_host(app_url)
        src_host = _extract_host(source_url)
        now = datetime.now(timezone.utc)

        # 1. Employer identity check
        if not company or company.lower() in {"unknown", "confidential", "stealth", "n/a"}:
            fraud_flags.append("Missing or opaque employer identity.")
        else:
            checks_passed.append("Employer identity present")

        # 2. Suspicious payment request check
        combined_text = f"{title}\n{desc}"
        for pat in PAYMENT_SCAM_PATTERNS:
            m = pat.search(combined_text)
            if m:
                fraud_flags.append(f"Suspicious payment or fee request detected ('{m.group(0)}').")

        # 3. Free email / fake recruiter mismatch check
        if recruiter_email:
            email_domain = recruiter_email.split("@")[-1]
            if email_domain in FREE_EMAIL_DOMAINS:
                fraud_flags.append(f"Recruiter email uses consumer free-mail domain ({email_domain}).")

        # 4. Inconsistent internship description check
        if "intern" in title.lower() and re.search(r"\b([5-9]|1\d)\+?\s+years?\s+(?:of\s+)?experience\b", desc, re.I):
            fraud_flags.append("Inconsistent job description: Internship requests 5+ years of experience.")

        # 5. Expiry check (deadline + closed keywords)
        is_expired = False
        parsed_deadline = _parse_deadline(deadline_str)
        if parsed_deadline and parsed_deadline < now.date():
            is_expired = True
            notes.append(f"Application deadline passed ({parsed_deadline.isoformat()}).")

        for pat in EXPIRED_PATTERNS:
            m = pat.search(combined_text)
            if m:
                is_expired = True
                notes.append(f"Closed/expired marker found ('{m.group(0)}').")

        # 6. Optional live HTTP confirmation (SSRF-protected, never bypassing CAPTCHA/auth or scraping LinkedIn)
        http_status: Optional[int] = None
        if check_live_url and app_url.startswith(("http://", "https://")):
            if app_host == "linkedin.com" or app_host.endswith(".linkedin.com"):
                notes.append("LinkedIn blocks automated HTTP checks (login/anti-bot wall); verify directly in your browser.")
            else:
                company_domain = re.sub(r"[^a-z0-9.-]", "", (job_payload.get("company_domain") or "").lower())
                safe_ok, safe_reason = validate_safe_external_url(
                    app_url,
                    require_known_job_host=bool(job_payload.get("_strict_host_allowlist", False)),
                    allow_http=False,
                    extra_allowed_hosts=[company_domain] if company_domain else None,
                )
                if not safe_ok:
                    fraud_flags.append(f"Unsafe or blocked URL target: {safe_reason}")
                else:
                    try:
                        resp = requests.get(
                            app_url,
                            headers={"User-Agent": settings.user_agent},
                            timeout=settings.discovery_request_timeout,
                            allow_redirects=False,
                        )
                        http_status = resp.status_code
                        if http_status in (301, 302, 303, 307, 308):
                            redir = resp.headers.get("Location") or ""
                            r_ok, _ = validate_safe_external_url(
                                redir,
                                require_known_job_host=bool(job_payload.get("_strict_host_allowlist", False)),
                                allow_http=False,
                                extra_allowed_hosts=[company_domain] if company_domain else None,
                            )
                            if not r_ok:
                                fraud_flags.append("Redirect to unsafe or internal target blocked by SSRF guard.")
                            else:
                                notes.append(f"Live URL redirected safely (HTTP {http_status}).")
                        elif http_status in (404, 410):
                            is_expired = True
                            notes.append(f"Official URL returned HTTP {http_status} (listing removed or expired).")
                        elif http_status == 200:
                            checks_passed.append("Live URL returned HTTP 200")
                            lower_body = resp.text[:12000].lower()
                            if any(pat.search(lower_body) for pat in EXPIRED_PATTERNS):
                                is_expired = True
                                notes.append("Live page indicates applications are closed.")
                        else:
                            notes.append(f"Live URL returned HTTP {http_status}; manual confirmation recommended.")
                    except Exception as exc:
                        notes.append(f"Live URL check unreachable: {exc}")

        # 7. Final classification
        is_official_domain = False
        company_slug = re.sub(r"[^a-z0-9]", "", company.lower())
        if app_host and (
            any(tok in app_host for tok in OFFICIAL_ATS_HOSTS)
            or (company_slug and len(company_slug) >= 4 and company_slug in app_host.replace("-", ""))
            or platform in ("greenhouse", "lever", "ashby", "smartrecruiters", "workday", "company_careers")
        ):
            is_official_domain = True
            checks_passed.append("Official company career domain or approved ATS board")

        is_credible_board = any(h in app_host or h in src_host for h in CREDIBLE_THIRD_PARTY_HOSTS) or platform in (
            "wellfound",
            "yc_directory",
            "t_hub",
            "nsrcel",
            "c_camp",
            "internshala",
            "instahyre",
            "unstop",
            "naukri",
            "remotive",
            "arbeitnow",
            "linkedin",
            "freshly_funded_radar",
        )

        if is_expired:
            status = "Expired"
        elif fraud_flags:
            status = "Unverified"
        elif is_official_domain and (not check_live_url or http_status == 200):
            status = "Verified"
        elif is_credible_board:
            status = "Listed"
            checks_passed.append("Credible third-party board or incubator listing")
        else:
            status = "Unverified"
            notes.append("Insufficient official career page confirmation.")

        is_suspicious = bool(fraud_flags)
        all_notes = fraud_flags + notes

        logs.append(
            structured_log(
                "verification_completed",
                status=status,
                is_suspicious=is_suspicious,
                http_status=http_status,
            )
        )

        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={
                "verification_status": status,
                "http_status": http_status,
                "checks_passed": checks_passed,
                "fraud_flags": fraud_flags,
                "verification_notes": all_notes,
                "is_suspicious": is_suspicious,
                "checked_url": app_url or source_url,
                "verified_at": now,
            },
            logs=logs,
            source_references=[u for u in (app_url, source_url) if u],
            warnings=fraud_flags,
        )
