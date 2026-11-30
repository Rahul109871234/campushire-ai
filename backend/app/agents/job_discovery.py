"""JobDiscoveryAgent: Multi-source permitted live ATS, career-page, search & curated discovery."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from app.agents.base import BaseAgent
from app.agents.resume_parser import (
    DOMAINS_AND_CONCEPTS,
    FRAMEWORKS_AND_TOOLS,
    PROGRAMMING_LANGUAGES,
    _extract_matches,
)
from app.agents.startup_discovery import _collect_ats_link, _ddg_search, _extract_json_array
from app.core.config import settings
from app.core.llm import get_embedding_provider, get_llm_provider
from app.core.logging import structured_log
from app.schemas.contracts import AgentResult
from data.seed_jobs import CURATED_INDIA_INTERNSHIPS


DEFAULT_GREENHOUSE_BOARDS = [
    "groww", "druva", "slice", "fivetran", "commerceiq", "rubrik", "databricks", "gitlab",
    "stripe", "zscaler", "coinbase", "mongodb", "grafanalabs", "twilio", "elastic", "cloudflare",
]
DEFAULT_LEVER_BOARDS = ["meesho", "fi", "cred", "paytm", "fampay"]
DEFAULT_ASHBY_BOARDS = ["sarvam", "composio", "atlan", "tekion"]
DEFAULT_SMARTRECRUITERS_BOARDS = ["BoschGroup", "NielsenIQ"]
DEFAULT_WORKDAY_TENANTS = [
    ("NVIDIA", "nvidia", "wd5", "NVIDIAExternalCareerSite"),
    ("Salesforce", "salesforce", "wd12", "External_Career_Site"),
    ("Adobe", "adobe", "wd5", "external_experienced"),
    ("Mastercard", "mastercard", "wd1", "CorporateCareers"),
    ("Cisco", "cisco", "wd5", "Cisco_Careers"),
]
INTERNSHALA_CATEGORY_URLS = [
    "https://internshala.com/internships/computer-science-internship/",
    "https://internshala.com/internships/backend-development-internship/",
    "https://internshala.com/internships/machine-learning-internship/",
    "https://internshala.com/internships/embedded-systems-internship/",
]

TARGET_CITY_PATTERNS = {
    "Bengaluru": re.compile(r"\b(?:bengaluru|bangalore|blr)\b", re.I),
    "Hyderabad": re.compile(r"\b(?:hyderabad|hyd)\b", re.I),
    "Pune": re.compile(r"\bpune\b", re.I),
    "Mumbai": re.compile(r"\bmumbai\b", re.I),
    "Delhi NCR": re.compile(r"\b(?:delhi\s*ncr|new\s*delhi|delhi|gurugram|gurgaon|noida)\b", re.I),
    "Remote India": re.compile(r"\bremote(?:\s*[-,]?\s*india)?\b", re.I),
}

ROLE_CATEGORY_RULES = [
    ("Generative AI / Agentic AI Intern", re.compile(r"\b(?:generative\s*ai|genai|agentic|llm|langchain|ai\s*agent)\b", re.I)),
    ("AI Engineer Intern", re.compile(r"\b(?:ai\s*engineer|artificial\s*intelligence)\b", re.I)),
    ("Machine Learning Intern", re.compile(r"\b(?:machine\s*learning|ml\s*intern|deep\s*learning|nlp)\b", re.I)),
    ("Data Scientist Intern", re.compile(r"\b(?:data\s*scien|analytics\s*intern)\b", re.I)),
    ("Full Stack Developer Intern", re.compile(r"\bfull\s*-?\s*stack\b", re.I)),
    ("Backend Developer Intern", re.compile(r"\b(?:backend|microservices|api\s*developer)\b", re.I)),
    ("Frontend Developer Intern", re.compile(r"\b(?:frontend|front-end|react\s*developer|ui\s*engineer)\b", re.I)),
    ("Cloud / DevOps Intern", re.compile(r"\b(?:cloud|devops|sre|platform\s*engineer|kubernetes)\b", re.I)),
    ("VLSI / Semiconductor Intern", re.compile(r"\b(?:vlsi|semiconductor|rtl|fpga|verilog|asic)\b", re.I)),
    ("Electronics and Embedded Systems Intern", re.compile(r"\b(?:embedded|firmware|electronics|rtos|microcontroller)\b", re.I)),
    ("Research Intern", re.compile(r"\bresearch\s*intern\b", re.I)),
    ("Software Development Engineer Intern", re.compile(r"\b(?:sde|software\s*(?:development\s*)?engineer|software\s*developer)\b", re.I)),
]

SENIOR_EXCLUSION_RE = re.compile(
    r"\b(?:senior|sr\.?|staff|principal|lead|director|vp|vice\s+president|head\s+of|architect|manager|iii|iv|\bii\b|\b2\b|\b3\b|\b4\b)\b",
    re.I,
)
NON_TECH_EXCLUSION_RE = re.compile(
    r"\b(?:marketing|sales|account\s+executive|recruiter|hr\b|human\s+resources|content|copywriter|finance|legal|counsel|operations|customer\s+(?:support|care|service|executive)|tele\s*caller|telecaller|call\s+center|cst\s*[-–]|travel\s*\(flights\)|business\s+development|growth\s+intern|product\s+ops)\b",
    re.I,
)
TECH_ENTRY_INCLUDE_RE = re.compile(
    r"\b(?:intern|internship|trainee|graduate|fresher|entry|associate|new\s+grad|sde\s*[-–]?\s*1|sde\s*i|software|backend|frontend|full\s*stack|data\s*scien|machine\s*learning|\bai\b|devops|cloud|embedded|vlsi|research)\b",
    re.I,
)


def compute_dedup_hash(company_name: str, title: str, location: str, app_url: str) -> str:
    norm = "|".join(
        [
            re.sub(r"\s+", " ", company_name.strip().lower()),
            re.sub(r"\s+", " ", title.strip().lower()),
            re.sub(r"\s+", " ", location.strip().lower()),
            app_url.strip().lower().rstrip("/"),
        ]
    )
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def classify_role_category(title: str, description: str) -> str:
    for label, pat in ROLE_CATEGORY_RULES:
        if pat.search(title):
            return label
    for label, pat in ROLE_CATEGORY_RULES:
        if pat.search(description[:400]):
            return label
    return "Software Development Engineer Intern"


def extract_grad_years(text: str) -> List[int]:
    return sorted({int(y) for y in re.findall(r"\b(202[4-9]|2030)\b", text or "")})


def extract_skills(title: str, description: str) -> List[str]:
    combined = f"{title}\n{description}"
    return sorted(set(_extract_matches(combined, PROGRAMMING_LANGUAGES + FRAMEWORKS_AND_TOOLS + DOMAINS_AND_CONCEPTS)))


def normalize_location(raw_location: str) -> tuple[str, bool]:
    text = raw_location or ""
    is_remote = bool(TARGET_CITY_PATTERNS["Remote India"].search(text))
    for city, pat in TARGET_CITY_PATTERNS.items():
        if city != "Remote India" and pat.search(text):
            return city, is_remote
    if is_remote:
        return "Remote India", True
    return raw_location.strip() or "Unspecified", False


def extract_domain(url: str) -> Optional[str]:
    try:
        host = urlparse(url).netloc.lower().split(":")[0]
        return host[4:] if host.startswith("www.") else (host or None)
    except Exception:
        return None


def _is_relevant_entry_role(title: str) -> bool:
    if NON_TECH_EXCLUSION_RE.search(title):
        return False
    if not TECH_ENTRY_INCLUDE_RE.search(title):
        return False
    if "intern" in title.lower() or "graduate" in title.lower() or "new grad" in title.lower():
        return True
    if SENIOR_EXCLUSION_RE.search(title):
        return False
    # Allow explicit entry-level titles (SDE I, Software Engineer I, Frontend Engineer, etc.)
    return bool(re.search(r"\b(?:sde\s*[-–]?\s*1|sde\s*i|engineer\s*i\b|entry|junior|associate|frontend\s+engineer|backend\s+engineer|software\s+engineer)\b", title, re.I))


class JobDiscoveryAgent(BaseAgent):
    """Discovers entry-level & internship opportunities from approved public APIs, career pages & seeds."""

    agent_name = "JobDiscoveryAgent"

    def __init__(self) -> None:
        super().__init__()
        self._robots_cache: Dict[str, robotparser.RobotFileParser] = {}
        self.headers = {"User-Agent": settings.user_agent}
        self._llm_career_lock = threading.Lock()
        self._llm_career_budget = 6

    def _can_fetch(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        rp = self._robots_cache.get(base)
        if rp is None:
            rp = robotparser.RobotFileParser()
            try:
                resp = requests.get(f"{base}/robots.txt", headers=self.headers, timeout=2.5)
                rp.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except Exception:
                rp.parse([])
            self._robots_cache[base] = rp
        try:
            return rp.can_fetch("*", url)
        except Exception:
            return True

    def _fetch_greenhouse_board(self, board_token: str, max_items: int) -> List[Dict[str, Any]]:
        api_url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
        results: List[Dict[str, Any]] = []
        resp = requests.get(api_url, headers=self.headers, timeout=settings.discovery_request_timeout)
        if resp.status_code != 200:
            return results
        payload = resp.json()
        for item in payload.get("jobs", []):
            title = (item.get("title") or "").strip()
            if not _is_relevant_entry_role(title):
                continue
            loc_raw = ((item.get("location") or {}).get("name") or "").strip()
            if not re.search(r"\b(?:india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|remote)\b", loc_raw, re.I):
                continue
            html_desc = item.get("content") or ""
            plain_desc = BeautifulSoup(html_desc, "html.parser").get_text(" ", strip=True)
            app_url = item.get("absolute_url") or f"https://boards.greenhouse.io/{board_token}/jobs/{item.get('id')}"
            results.append(
                {
                    "title": title,
                    "company_name": board_token.replace("-", " ").title(),
                    "company_domain": "boards.greenhouse.io",
                    "raw_location": loc_raw,
                    "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                    "internship_duration": None,
                    "stipend_text": None,
                    "eligibility_criteria": None,
                    "description_text": plain_desc[:4000],
                    "application_deadline": None,
                    "application_url": app_url,
                    "source_url": api_url,
                    "source_platform": "greenhouse",
                }
            )
            if len(results) >= max_items:
                break
        return results

    def _fetch_lever_board(self, company_slug: str, max_items: int) -> List[Dict[str, Any]]:
        api_url = f"https://api.lever.co/v0/postings/{company_slug}?mode=json"
        results: List[Dict[str, Any]] = []
        resp = requests.get(api_url, headers=self.headers, timeout=settings.discovery_request_timeout)
        if resp.status_code != 200:
            return results
        postings = resp.json()
        if not isinstance(postings, list):
            return results
        for item in postings:
            title = (item.get("text") or "").strip()
            if not _is_relevant_entry_role(title):
                continue
            cats = item.get("categories") or {}
            loc_raw = (cats.get("location") or "").strip()
            if not re.search(r"\b(?:india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|remote)\b", loc_raw, re.I):
                continue
            desc = item.get("descriptionPlain") or ""
            app_url = item.get("hostedUrl") or item.get("applyUrl") or ""
            if not app_url:
                continue
            results.append(
                {
                    "title": title,
                    "company_name": company_slug.replace("-", " ").title(),
                    "company_domain": "jobs.lever.co",
                    "raw_location": loc_raw,
                    "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                    "internship_duration": None,
                    "stipend_text": None,
                    "eligibility_criteria": None,
                    "description_text": desc[:4000],
                    "application_deadline": None,
                    "application_url": app_url,
                    "source_url": api_url,
                    "source_platform": "lever",
                }
            )
            if len(results) >= max_items:
                break
        return results

    def _fetch_ashby_board(self, company_slug: str, max_items: int) -> List[Dict[str, Any]]:
        api_url = f"https://api.ashbyhq.com/posting-api/job-board/{company_slug}"
        results: List[Dict[str, Any]] = []
        resp = requests.get(api_url, headers=self.headers, timeout=settings.discovery_request_timeout)
        if resp.status_code != 200:
            return results
        postings = resp.json().get("jobs", [])
        for item in postings:
            title = (item.get("title") or "").strip()
            if not _is_relevant_entry_role(title):
                continue
            loc_raw = (item.get("location") or "").strip()
            has_india_city = bool(re.search(r"\b(?:india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|gurugram|noida)\b", loc_raw, re.I))
            if not has_india_city:
                if item.get("isRemote") and (not loc_raw or "india" in loc_raw.lower() or "anywhere" in loc_raw.lower()):
                    loc_raw = "Remote India"
                else:
                    continue
            desc = BeautifulSoup(item.get("descriptionHtml") or item.get("descriptionPlain") or "", "html.parser").get_text(" ", strip=True)
            app_url = item.get("jobUrl") or item.get("applyUrl") or f"https://jobs.ashbyhq.com/{company_slug}/{item.get('id')}"
            results.append(
                {
                    "title": title,
                    "company_name": company_slug.replace("-", " ").title(),
                    "company_domain": "jobs.ashbyhq.com",
                    "raw_location": loc_raw,
                    "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                    "internship_duration": None,
                    "stipend_text": None,
                    "eligibility_criteria": None,
                    "description_text": desc[:4000],
                    "application_deadline": None,
                    "application_url": app_url,
                    "source_url": api_url,
                    "source_platform": "ashby",
                }
            )
            if len(results) >= max_items:
                break
        return results

    def _fetch_official_career_page(self, careers_url: str, company_name: str, default_city: str) -> List[Dict[str, Any]]:
        if not careers_url or not careers_url.startswith(("http://", "https://")) or not self._can_fetch(careers_url):
            return []
        results: List[Dict[str, Any]] = []
        try:
            resp = requests.get(careers_url, headers=self.headers, timeout=6.0)
            if resp.status_code != 200 or "html" not in resp.headers.get("content-type", "").lower():
                return []
            soup = BeautifulSoup(resp.text, "html.parser")

            # 1. Extract structured Schema.org JobPosting JSON-LD when published
            for sc in soup.find_all("script", type="application/ld+json"):
                try:
                    raw = json.loads(sc.string or "{}")
                    items = raw if isinstance(raw, list) else [raw]
                    for jp in items:
                        if isinstance(jp, dict) and jp.get("@type") == "JobPosting":
                            title = (jp.get("title") or "").strip()
                            if not title or not _is_relevant_entry_role(title):
                                continue
                            desc = BeautifulSoup(jp.get("description") or "", "html.parser").get_text(" ", strip=True)
                            results.append(
                                {
                                    "title": title,
                                    "company_name": company_name,
                                    "company_domain": extract_domain(careers_url),
                                    "raw_location": default_city,
                                    "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                                    "internship_duration": None,
                                    "stipend_text": None,
                                    "eligibility_criteria": None,
                                    "description_text": desc[:3000],
                                    "application_deadline": jp.get("validThrough"),
                                    "application_url": jp.get("url") or careers_url,
                                    "source_url": careers_url,
                                    "source_platform": "company_careers",
                                }
                            )
                except Exception:
                    continue

            # 2. Extract direct internship/engineer job anchors on company careers pages
            for a in soup.find_all("a", href=True):
                txt = a.get_text(" ", strip=True)
                if 8 <= len(txt) <= 110 and _is_relevant_entry_role(txt) and "intern" in txt.lower():
                    href = urljoin(careers_url, a["href"])
                    results.append(
                        {
                            "title": txt,
                            "company_name": company_name,
                            "company_domain": extract_domain(careers_url),
                            "raw_location": default_city,
                            "employment_type": "Internship",
                            "internship_duration": None,
                            "stipend_text": None,
                            "eligibility_criteria": None,
                            "description_text": f"Discovered on {company_name} official careers page ({careers_url}).",
                            "application_deadline": None,
                            "application_url": href,
                            "source_url": careers_url,
                            "source_platform": "company_careers",
                        }
                    )
                    if len(results) >= 5:
                        break
            # 3. Extract ATS board links embedded on the official careers page
            page_gh: Set[str] = set()
            page_lv: Set[str] = set()
            page_ab: Set[str] = set()
            for a in soup.find_all("a", href=True):
                _collect_ats_link(urljoin(careers_url, a["href"]), page_gh, page_lv, page_ab)
            for slug in sorted(page_gh):
                results.extend(self._fetch_greenhouse_board(slug, 8))
            for slug in sorted(page_lv):
                results.extend(self._fetch_lever_board(slug, 8))
            for slug in sorted(page_ab):
                results.extend(self._fetch_ashby_board(slug, 8))

            # 4. LLM-assisted extraction ONLY when live HTML explicitly mentions internships & structured extraction found none
            if not results:
                visible_text = soup.get_text(" ", strip=True)
                if re.search(r"\b(?:intern|internship|university\s+grad|student)\b", visible_text, re.I):
                    can_llm = False
                    with self._llm_career_lock:
                        if self._llm_career_budget > 0:
                            self._llm_career_budget -= 1
                            can_llm = True
                    llm = get_llm_provider() if can_llm else None
                    if llm is not None:
                        sys_p = (
                            "Extract ONLY explicitly listed open technical internship or entry-level engineering positions from the company "
                            "career page text. NEVER invent roles, stipends, deadlines, or URLs. Return a JSON array of "
                            "[{\"title\": \"...\", \"location\": \"...\", \"employment_type\": \"Internship|Full-Time Entry\"}] or []."
                        )
                        raw_llm = llm.complete(
                            sys_p,
                            f"Company: {company_name}\nDefault City: {default_city}\nCareers URL: {careers_url}\n\nPage Text:\n{visible_text[:3500]}",
                            max_tokens=450,
                            temperature=0.1,
                        )
                        for item in _extract_json_array(raw_llm or ""):
                            t = (item.get("title") or "").strip()
                            if t and _is_relevant_entry_role(t) and t.lower() in visible_text.lower():
                                results.append(
                                    {
                                        "title": t,
                                        "company_name": company_name,
                                        "company_domain": extract_domain(careers_url),
                                        "raw_location": (item.get("location") or default_city).strip() or default_city,
                                        "employment_type": "Internship" if "intern" in t.lower() else "Full-Time Entry",
                                        "internship_duration": None,
                                        "stipend_text": None,
                                        "eligibility_criteria": None,
                                        "description_text": f"Extracted from {company_name} official careers page ({careers_url}).",
                                        "application_deadline": None,
                                        "application_url": careers_url,
                                        "source_url": careers_url,
                                        "source_platform": "company_careers",
                                    }
                                )
        except Exception:
            return []
        return results

    def _fetch_ddgs_search(self, cities: List[str], roles: List[str], max_items: int) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        target_role = roles[0] if roles else "Software Engineer Intern"
        city_clause = " OR ".join(f'"{c}"' for c in cities[:3])
        queries = [
            f'site:boards.greenhouse.io "{target_role}" ({city_clause})',
            f'site:jobs.lever.co "intern" ({city_clause})',
            f'("software intern" OR "AI intern") ({city_clause}) site:wellfound.com OR site:ycombinator.com',
        ]
        for q in queries:
            urls = _ddg_search(q, max_results=min(max_items, 6))
            for href in urls:
                domain = extract_domain(href) or ""
                platform = (
                    "greenhouse"
                    if "greenhouse.io" in domain
                    else "lever"
                    if "lever.co" in domain
                    else "wellfound"
                    if "wellfound.com" in domain
                    else "yc_directory"
                    if "ycombinator.com" in domain
                    else "company_careers"
                )
                slug_parts = [p for p in urlparse(href).path.split("/") if p]
                company_guess = slug_parts[0].replace("-", " ").title() if slug_parts else domain
                results.append(
                    {
                        "title": f"{target_role} ({company_guess})",
                        "company_name": company_guess,
                        "company_domain": domain,
                        "raw_location": cities[0] if cities else "India",
                        "employment_type": "Internship",
                        "internship_duration": None,
                        "stipend_text": None,
                        "eligibility_criteria": None,
                        "description_text": f"Public opportunity discovered at {href}.",
                        "application_deadline": None,
                        "application_url": href,
                        "source_url": href,
                        "source_platform": platform,
                    }
                )
            time.sleep(settings.discovery_rate_limit_delay)
        return results

    def _fetch_smartrecruiters_board(self, company_slug: str, max_items: int) -> List[Dict[str, Any]]:
        api_url = f"https://api.smartrecruiters.com/v1/companies/{company_slug}/postings?limit=50"
        results: List[Dict[str, Any]] = []
        resp = requests.get(api_url, headers=self.headers, timeout=settings.discovery_request_timeout)
        if resp.status_code != 200:
            return results
        for item in resp.json().get("content", []):
            title = (item.get("name") or "").strip()
            if not _is_relevant_entry_role(title):
                continue
            loc_obj = item.get("location") or {}
            country = (loc_obj.get("country") or "").lower()
            city_raw = (loc_obj.get("city") or "").strip()
            if country != "in" and not re.search(r"\b(?:india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi)\b", city_raw, re.I):
                continue
            post_id = item.get("id")
            app_url = f"https://jobs.smartrecruiters.com/{company_slug}/{post_id}" if post_id else api_url
            comp_label = ((item.get("company") or {}).get("name") or company_slug).strip()
            dept = ((item.get("department") or {}).get("label") or "").strip()
            results.append(
                {
                    "title": title,
                    "company_name": comp_label,
                    "company_domain": "jobs.smartrecruiters.com",
                    "raw_location": city_raw or "India",
                    "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                    "internship_duration": None,
                    "stipend_text": None,
                    "eligibility_criteria": None,
                    "description_text": f"{comp_label} {dept} role in {city_raw or 'India'}.",
                    "application_deadline": None,
                    "application_url": app_url,
                    "source_url": api_url,
                    "source_platform": "smartrecruiters",
                }
            )
            if len(results) >= max_items:
                break
        return results

    def _fetch_instahyre_jobs(self, max_items: int) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        base_api = "https://www.instahyre.com/api/v1/job_search"
        if not self._can_fetch(base_api):
            return results
        for offset in (0, 35, 70, 105):
            if len(results) >= max_items:
                break
            try:
                resp = requests.get(
                    f"{base_api}?offset={offset}&job_type=0",
                    headers={"User-Agent": settings.user_agent, "Accept": "application/json"},
                    timeout=settings.discovery_request_timeout,
                )
                if resp.status_code != 200:
                    break
                for obj in resp.json().get("objects", []):
                    title = (obj.get("title") or "").strip()
                    if not _is_relevant_entry_role(title):
                        continue
                    loc_raw = (obj.get("locations") or "").strip()
                    emp = obj.get("employer") or {}
                    comp = (emp.get("company_name") or "").strip()
                    pub_url = (obj.get("public_url") or "").strip()
                    if not comp or not pub_url:
                        continue
                    kws = ", ".join(str(k) for k in (obj.get("keywords") or []) if k)
                    note = (emp.get("instahyre_note") or emp.get("instahyre_note_short") or "").strip()
                    results.append(
                        {
                            "title": title,
                            "company_name": comp,
                            "company_domain": "instahyre.com",
                            "raw_location": loc_raw or "Bengaluru",
                            "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                            "internship_duration": None,
                            "stipend_text": None,
                            "eligibility_criteria": None,
                            "description_text": f"{note} Skills: {kws}".strip()[:3000],
                            "application_deadline": None,
                            "application_url": pub_url,
                            "source_url": f"{base_api}?offset={offset}&job_type=0",
                            "source_platform": "instahyre",
                        }
                    )
                    if len(results) >= max_items:
                        break
            except Exception:
                break
        return results

    def _fetch_internshala_internships(self, max_items: int) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        browser_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CampusHireAI-Aggregator/1.0",
            "Accept-Language": "en-IN,en;q=0.9",
        }
        for page_url in INTERNSHALA_CATEGORY_URLS:
            if len(results) >= max_items or not self._can_fetch(page_url):
                continue
            try:
                resp = requests.get(page_url, headers=browser_headers, timeout=settings.discovery_request_timeout)
                if resp.status_code != 200:
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                cards = soup.select(".individual_internship, [internshipid]")
                for card in cards:
                    link_el = card.select_one("a[href*='/internship/detail/']")
                    if not link_el:
                        continue
                    href = urljoin("https://internshala.com", link_el.get("href", "").strip())
                    title = link_el.get_text(" ", strip=True)
                    if not title or not _is_relevant_entry_role(f"{title} Intern"):
                        continue
                    comp_el = card.select_one(".company-name, .company_name, p.company-name")
                    comp = re.sub(r"\s*Actively\s+hiring\s*$", "", comp_el.get_text(" ", strip=True), flags=re.I).strip() if comp_el else ""
                    if not comp:
                        continue
                    card_txt = card.get_text(" | ", strip=True)
                    loc_el = card.select_one(".locations, .location_link")
                    loc_raw = loc_el.get_text(" ", strip=True) if loc_el else card_txt
                    if "work from home" in loc_raw.lower():
                        loc_raw = "Remote India"
                    stipend_el = card.select_one(".stipend")
                    stipend_txt = stipend_el.get_text(" ", strip=True) if stipend_el else None
                    m_dur = re.search(r"\b(\d+\s*(?:Months?|Weeks?))\b", card_txt, re.I)
                    dur_txt = m_dur.group(1) if m_dur else None
                    results.append(
                        {
                            "title": title if "intern" in title.lower() else f"{title} Intern",
                            "company_name": comp,
                            "company_domain": "internshala.com",
                            "raw_location": loc_raw,
                            "employment_type": "Internship",
                            "internship_duration": dur_txt,
                            "stipend_text": stipend_txt,
                            "eligibility_criteria": None,
                            "description_text": card_txt[:2500],
                            "application_deadline": None,
                            "application_url": href,
                            "source_url": page_url,
                            "source_platform": "internshala",
                        }
                    )
                    if len(results) >= max_items:
                        break
            except Exception:
                continue
        return results

    def _fetch_remotive_jobs(self, max_items: int) -> List[Dict[str, Any]]:
        api_url = "https://remotive.com/api/remote-jobs?limit=60"
        results: List[Dict[str, Any]] = []
        try:
            resp = requests.get(api_url, headers=self.headers, timeout=settings.discovery_request_timeout)
            if resp.status_code != 200:
                return results
            for item in resp.json().get("jobs", []):
                title = (item.get("title") or "").strip()
                if not _is_relevant_entry_role(title):
                    continue
                loc_raw = (item.get("candidate_required_location") or "").strip()
                if not re.search(r"\b(?:india|anywhere|worldwide|apac|asia)\b", loc_raw, re.I):
                    continue
                comp = (item.get("company_name") or "").strip()
                app_url = (item.get("url") or "").strip()
                if not comp or not app_url:
                    continue
                desc = BeautifulSoup(item.get("description") or "", "html.parser").get_text(" ", strip=True)
                results.append(
                    {
                        "title": title,
                        "company_name": comp,
                        "company_domain": "remotive.com",
                        "raw_location": "Remote India",
                        "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                        "internship_duration": None,
                        "stipend_text": (item.get("salary") or None),
                        "eligibility_criteria": None,
                        "description_text": desc[:3000],
                        "application_deadline": None,
                        "application_url": app_url,
                        "source_url": api_url,
                        "source_platform": "remotive",
                    }
                )
                if len(results) >= max_items:
                    break
        except Exception:
            return results
        return results

    def _fetch_workday_board(self, company_label: str, tenant: str, wd_host: str, site: str, max_items: int) -> List[Dict[str, Any]]:
        api_url = f"https://{tenant}.{wd_host}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
        results: List[Dict[str, Any]] = []
        for search_text in ("Intern India", "Software Engineer India"):
            if len(results) >= max_items:
                break
            try:
                resp = requests.post(
                    api_url,
                    json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": search_text},
                    headers={"User-Agent": settings.user_agent, "Content-Type": "application/json", "Accept": "application/json"},
                    timeout=settings.discovery_request_timeout,
                )
                if resp.status_code != 200:
                    continue
                for item in resp.json().get("jobPostings", []):
                    title = (item.get("title") or "").strip()
                    if not _is_relevant_entry_role(title):
                        continue
                    loc_raw = (item.get("locationsText") or "").strip()
                    ext_path = (item.get("externalPath") or "").strip()
                    combined_loc = f"{loc_raw} {ext_path}"
                    if not re.search(r"\b(?:india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|noida|gurugram)\b", combined_loc, re.I):
                        continue
                    app_url = f"https://{tenant}.{wd_host}.myworkdayjobs.com/en-US/{site}{ext_path}" if ext_path else api_url
                    results.append(
                        {
                            "title": title,
                            "company_name": company_label,
                            "company_domain": f"{tenant}.{wd_host}.myworkdayjobs.com",
                            "raw_location": loc_raw or ext_path,
                            "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                            "internship_duration": None,
                            "stipend_text": None,
                            "eligibility_criteria": None,
                            "description_text": f"{company_label} Workday role ({item.get('postedOn', 'Active')}): {title} in {loc_raw or 'India'}.",
                            "application_deadline": None,
                            "application_url": app_url,
                            "source_url": api_url,
                            "source_platform": "workday",
                        }
                    )
                    if len(results) >= max_items:
                        break
            except Exception:
                continue
        return results

    def _fetch_unstop_internships(self, max_items: int) -> List[Dict[str, Any]]:
        api_url = "https://unstop.com/api/public/opportunity/search-result?opportunity=internships&page=1&per_page=35&searchTerm=software"
        results: List[Dict[str, Any]] = []
        if not self._can_fetch(api_url):
            return results
        try:
            resp = requests.get(
                api_url,
                headers={"User-Agent": settings.user_agent, "Accept": "application/json"},
                timeout=settings.discovery_request_timeout,
            )
            if resp.status_code != 200:
                return results
            for item in resp.json().get("data", {}).get("data", []):
                if item.get("regn_open") == 0:
                    continue
                title = (item.get("title") or "").strip()
                if not _is_relevant_entry_role(f"{title} Intern"):
                    continue
                org = (item.get("organisation") or {}).get("name") or ""
                pub_url = (item.get("public_url") or "").strip()
                if not org or not pub_url:
                    continue
                jd = item.get("jobDetail") or {}
                jtype = (jd.get("type") or "").lower()
                locs = jd.get("locations") or item.get("locations") or []
                loc_str = "Remote India" if jtype == "wfh" else (", ".join(str(x) for x in locs if isinstance(x, str)) or "Remote India")
                min_s, max_s = jd.get("min_salary"), jd.get("max_salary")
                stipend = f"INR {min_s}-{max_s}/mo" if min_s and max_s else (f"INR {min_s or max_s}/mo" if (min_s or max_s) else None)
                skills_raw = ", ".join(str(s.get("skill") if isinstance(s, dict) else s) for s in (item.get("required_skills") or []) if s)
                end_dt = (item.get("end_date") or "").split("T")[0] or None
                if end_dt and end_dt < datetime.now(timezone.utc).date().isoformat():
                    continue
                results.append(
                    {
                        "title": title if "intern" in title.lower() else f"{title} Intern",
                        "company_name": org.strip(),
                        "company_domain": "unstop.com",
                        "raw_location": loc_str,
                        "employment_type": "Internship",
                        "internship_duration": None,
                        "stipend_text": stipend,
                        "eligibility_criteria": None,
                        "description_text": f"Unstop Internship at {org}. Skills: {skills_raw}".strip()[:2500],
                        "application_deadline": end_dt,
                        "application_url": f"https://unstop.com/{pub_url.lstrip('/')}",
                        "source_url": api_url,
                        "source_platform": "unstop",
                    }
                )
                if len(results) >= max_items:
                    break
        except Exception:
            return results
        return results

    def _fetch_freshly_funded_radar(self, max_items: int = 35) -> List[Dict[str, Any]]:
        """Fetch live roles from the open-source Freshly-Funded Startups Radar JSON feed."""
        results: List[Dict[str, Any]] = []
        feed_url = "https://hemant2ai.github.io/Freshly-Funded-Startups-Hiring/data/startups_hub.json"
        health_url = "https://hemant2ai.github.io/Freshly-Funded-Startups-Hiring/data/link_health.json"
        portal_url = "https://hemant2ai.github.io/Freshly-Funded-Startups-Hiring/"
        broken_urls: set[str] = set()
        try:
            h_resp = requests.get(health_url, timeout=8, headers={"User-Agent": "CampusHireAI/1.0"})
            if h_resp.status_code == 200:
                h_payload = h_resp.json()
                for u, info in (h_payload.get("urls") or {}).items():
                    if isinstance(info, dict) and info.get("status") == "broken":
                        broken_urls.add(str(u).rstrip("/").lower())
        except Exception:
            pass
        try:
            resp = requests.get(feed_url, timeout=15, headers={"User-Agent": "CampusHireAI/1.0"})
            if resp.status_code != 200:
                return results
            payload = resp.json()
            jobs = payload.get("jobs") or []
            for item in jobs:
                title = str(item.get("Role/Title") or "").strip()
                company = str(item.get("Company") or "").strip()
                app_url = str(item.get("Application Link") or "").strip()
                if not title or not company or not app_url:
                    continue
                norm_app = app_url.rstrip("/").lower()
                board_base = "/".join(norm_app.split("/")[:4])
                if norm_app in broken_urls or board_base in broken_urls:
                    continue

                geo_scope = str(item.get("Geo Scope") or "").strip()
                geo_low = geo_scope.lower()
                if "us work auth only" in geo_low:
                    continue

                loc_raw = str(item.get("Location") or "").strip()
                work_mode = str(item.get("Work Mode") or "").strip()
                loc_low = loc_raw.lower()
                is_india_loc = any(
                    k in loc_low
                    for k in ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "delhi", "gurugram", "gurgaon", "noida", "chennai")
                )
                is_global_remote = ("worldwide" in geo_low or "anywhere" in geo_low or "india" in geo_low or "apac" in geo_low) and (
                    "remote" in work_mode.lower() or "worldwide" in geo_low or "anywhere" in geo_low or is_india_loc
                )
                if not (is_india_loc or is_global_remote):
                    continue

                if SENIOR_EXCLUSION_RE.search(title) or NON_TECH_EXCLUSION_RE.search(title):
                    continue

                team_size_raw = item.get("Team Size")
                try:
                    team_size = int(team_size_raw) if team_size_raw is not None else 999
                except (TypeError, ValueError):
                    team_size = 999
                is_founding_builder = bool(item.get("is_founding_builder")) or (
                    ("founding" in title.lower() or "product engineer" in title.lower()) and team_size <= 30
                )
                if not (_is_relevant_entry_role(title) or is_founding_builder):
                    continue

                salary_raw = str(item.get("Salary / Equity") or "").strip()
                stipend_text = salary_raw if salary_raw and salary_raw.lower() not in {"undisclosed", "n/a", "none", "-"} else None

                stage = str(item.get("Stage") or "").strip()
                batch = str(item.get("Batch / Round") or "").strip()
                vc = str(item.get("VC Backers") or "").strip()
                founding_sig = str(item.get("Founding Signal") or "").strip()
                role_track = str(item.get("Role Track") or "").strip()
                oss_repo = str(item.get("OSS Repo") or "").strip()
                posted = str(item.get("Posted Date") or "").strip()
                domain = re.sub(r"[^a-z0-9]", "", company.lower()) + ".com"

                elig_parts = [p for p in (stage, batch, f"Team {team_size}" if team_size < 999 else "", vc, "OSS Repo" if oss_repo.startswith("http") else "") if p]
                desc_parts = [
                    f"{company} ({stage or 'Early Stage'}, {batch or 'Freshly Funded'})",
                    f"Track: {role_track}" if role_track else "",
                    f"Founding Signal: {founding_sig}" if founding_sig else "",
                    f"VC Backers: {vc}" if vc else "",
                    f"OSS Repo: {oss_repo}" if oss_repo.startswith("http") else "",
                    f"Work Mode: {work_mode} ({geo_scope})" if work_mode or geo_scope else "",
                    f"Posted: {posted}" if posted else "",
                ]

                results.append(
                    {
                        "title": title[:220],
                        "company_name": company[:160],
                        "company_domain": domain,
                        "raw_location": loc_raw if is_india_loc else "Remote India",
                        "employment_type": "Internship" if "intern" in title.lower() else "Full-Time Entry",
                        "internship_duration": "3-6 Months" if "intern" in title.lower() else None,
                        "stipend_text": stipend_text[:120] if stipend_text else None,
                        "eligibility_criteria": " | ".join(elig_parts)[:240] if elig_parts else None,
                        "description_text": ". ".join(p for p in desc_parts if p)[:2500],
                        "application_deadline": None,
                        "application_url": app_url,
                        "source_url": portal_url,
                        "source_platform": "freshly_funded_radar",
                    }
                )
                if len(results) >= max_items:
                    break
        except Exception:
            return results
        return results

    def _execute(
        self,
        cities: List[str],
        roles: Optional[List[str]] = None,
        greenhouse_boards: Optional[List[str]] = None,
        lever_boards: Optional[List[str]] = None,
        ashby_boards: Optional[List[str]] = None,
        career_pages: Optional[List[Dict[str, str]]] = None,
        include_live_web: bool = False,
        include_curated_seeds: bool = True,
        max_per_source: int = 15,
    ) -> AgentResult:
        with self._llm_career_lock:
            self._llm_career_budget = 6
        logs = [structured_log("discovery_started", cities=cities, live_web=include_live_web)]
        warnings: List[str] = []
        source_refs: List[str] = []
        raw_candidates: List[Dict[str, Any]] = []

        if include_curated_seeds:
            for item in CURATED_INDIA_INTERNSHIPS:
                raw_candidates.append({**item, "raw_location": item["location"]})
            source_refs.append("curated_india_tech_seed_registry")
            logs.append(structured_log("seed_registry_loaded", count=len(CURATED_INDIA_INTERNSHIPS)))

        if include_live_web and settings.discovery_enable_live_web:
            from concurrent.futures import ThreadPoolExecutor

            gh_list = list(dict.fromkeys(DEFAULT_GREENHOUSE_BOARDS + (greenhouse_boards or [])))
            lv_list = list(dict.fromkeys(DEFAULT_LEVER_BOARDS + (lever_boards or [])))
            ab_list = list(dict.fromkeys(DEFAULT_ASHBY_BOARDS + (ashby_boards or [])))

            with ThreadPoolExecutor(max_workers=12) as ex:
                gh_futs = {b: ex.submit(self._fetch_greenhouse_board, b, max_per_source) for b in gh_list}
                lv_futs = {s: ex.submit(self._fetch_lever_board, s, max_per_source) for s in lv_list}
                ab_futs = {s: ex.submit(self._fetch_ashby_board, s, max_per_source) for s in ab_list}
                sr_futs = {s: ex.submit(self._fetch_smartrecruiters_board, s, max_per_source) for s in DEFAULT_SMARTRECRUITERS_BOARDS}
                ih_fut = ex.submit(self._fetch_instahyre_jobs, max(max_per_source, 25))
                is_fut = ex.submit(self._fetch_internshala_internships, max(max_per_source, 30))
                rm_fut = ex.submit(self._fetch_remotive_jobs, max_per_source)
                un_fut = ex.submit(self._fetch_unstop_internships, max(max_per_source, 25))
                ff_fut = ex.submit(self._fetch_freshly_funded_radar, max(max_per_source, 35))
                wd_futs = {
                    comp: (f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs", ex.submit(self._fetch_workday_board, comp, tenant, wd, site, max_per_source))
                    for comp, tenant, wd, site in DEFAULT_WORKDAY_TENANTS
                }
                cp_futs = [
                    (cp, ex.submit(self._fetch_official_career_page, cp["careers_url"], cp["company_name"], cp.get("city", "Bengaluru")))
                    for cp in (career_pages or [])
                ]

                for board, fut in gh_futs.items():
                    try:
                        gh = fut.result()
                        raw_candidates.extend(gh)
                        if gh:
                            source_refs.append(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs")
                    except Exception as exc:
                        warnings.append(f"Greenhouse board '{board}' fetch warning: {exc}")

                for slug, fut in lv_futs.items():
                    try:
                        lv = fut.result()
                        raw_candidates.extend(lv)
                        if lv:
                            source_refs.append(f"https://api.lever.co/v0/postings/{slug}")
                    except Exception as exc:
                        warnings.append(f"Lever board '{slug}' fetch warning: {exc}")

                for slug, fut in ab_futs.items():
                    try:
                        ab = fut.result()
                        raw_candidates.extend(ab)
                        if ab:
                            source_refs.append(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
                    except Exception as exc:
                        warnings.append(f"Ashby board '{slug}' fetch warning: {exc}")

                for slug, fut in sr_futs.items():
                    try:
                        sr = fut.result()
                        raw_candidates.extend(sr)
                        if sr:
                            source_refs.append(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings")
                    except Exception as exc:
                        warnings.append(f"SmartRecruiters '{slug}' fetch warning: {exc}")

                for label, fut, ref in (
                    ("Instahyre", ih_fut, "https://www.instahyre.com/api/v1/job_search"),
                    ("Internshala", is_fut, "https://internshala.com/internships/computer-science-internship/"),
                    ("Remotive", rm_fut, "https://remotive.com/api/remote-jobs"),
                    ("Unstop", un_fut, "https://unstop.com/api/public/opportunity/search-result?opportunity=internships"),
                    ("Freshly-Funded Radar", ff_fut, "https://hemant2ai.github.io/Freshly-Funded-Startups-Hiring/data/startups_hub.json"),
                ):
                    try:
                        pl_jobs = fut.result()
                        raw_candidates.extend(pl_jobs)
                        if pl_jobs:
                            source_refs.append(ref)
                    except Exception as exc:
                        warnings.append(f"{label} fetch warning: {exc}")

                for comp, (ref, fut) in wd_futs.items():
                    try:
                        wd_jobs = fut.result()
                        raw_candidates.extend(wd_jobs)
                        if wd_jobs:
                            source_refs.append(ref)
                    except Exception as exc:
                        warnings.append(f"Workday '{comp}' fetch warning: {exc}")

                for cp, fut in cp_futs:
                    try:
                        c_jobs = fut.result()
                        raw_candidates.extend(c_jobs)
                        if c_jobs:
                            source_refs.append(cp["careers_url"])
                    except Exception as exc:
                        warnings.append(f"Career page '{cp.get('careers_url')}' warning: {exc}")

            try:
                web_hits = self._fetch_ddgs_search(cities, roles or [], max_per_source)
                raw_candidates.extend(web_hits)
                if web_hits:
                    source_refs.append("ddgs_public_web_search")
            except Exception as exc:
                warnings.append(f"Web discovery warning: {exc}")

        requested_cities = {c.lower() for c in cities}
        requested_roles = {r.lower() for r in (roles or [])}
        embedder = get_embedding_provider()
        now = datetime.now(timezone.utc)

        seen_hashes: set[str] = set()
        normalized_jobs: List[Dict[str, Any]] = []
        duplicates_skipped = 0

        for cand in raw_candidates:
            title = cand["title"].strip()
            company = cand["company_name"].strip()
            loc, is_remote = normalize_location(cand.get("raw_location") or cand.get("location") or "")

            if requested_cities:
                city_match = loc.lower() in requested_cities or (is_remote and "remote india" in requested_cities)
                if not city_match:
                    continue

            role_cat = classify_role_category(title, cand.get("description_text", ""))
            if requested_roles and role_cat.lower() not in requested_roles:
                continue

            app_url = cand["application_url"].strip()
            dedup_hash = compute_dedup_hash(company, title, loc, app_url)
            if dedup_hash in seen_hashes:
                duplicates_skipped += 1
                continue
            seen_hashes.add(dedup_hash)

            desc = cand.get("description_text", "")
            elig_text = cand.get("eligibility_criteria") or ""
            skills = extract_skills(title, f"{desc}\n{elig_text}")
            grad_years = extract_grad_years(f"{elig_text}\n{desc}")
            vec = embedder.embed(f"{title} {role_cat} {company} {loc} {' '.join(skills)} {desc[:800]}")

            normalized_jobs.append(
                {
                    "dedup_hash": dedup_hash,
                    "title": title,
                    "role_category": role_cat,
                    "company_name": company,
                    "company_domain": cand.get("company_domain") or extract_domain(app_url),
                    "location": loc,
                    "is_remote_india": is_remote,
                    "employment_type": cand.get("employment_type", "Internship"),
                    "internship_duration": cand.get("internship_duration"),
                    "stipend_text": cand.get("stipend_text"),
                    "eligibility_criteria": cand.get("eligibility_criteria"),
                    "eligible_grad_years": grad_years,
                    "required_skills": skills,
                    "description_text": desc,
                    "application_deadline": cand.get("application_deadline"),
                    "application_url": app_url,
                    "source_url": cand["source_url"],
                    "source_platform": cand.get("source_platform", "company_careers"),
                    "discovered_at": now,
                    "embedding_vector": vec,
                }
            )

        normalized_jobs.sort(
            key=lambda j: (
                0 if "intern" in (j.get("employment_type") or "").lower() or "intern" in j["title"].lower() else 1,
                j["company_name"],
            )
        )

        logs.append(
            structured_log(
                "discovery_completed",
                raw_count=len(raw_candidates),
                normalized_count=len(normalized_jobs),
                duplicates_skipped=duplicates_skipped,
            )
        )

        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={"jobs": normalized_jobs, "duplicates_skipped": duplicates_skipped},
            logs=logs,
            source_references=list(dict.fromkeys(source_refs)),
            warnings=warnings,
        )
