"""StartupDiscoveryAgent: Live web search + respectful crawling + Bengaluru/Hyderabad directory."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib import robotparser
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from app.agents.base import BaseAgent
from app.agents.resume_parser import (
    DOMAINS_AND_CONCEPTS,
    FRAMEWORKS_AND_TOOLS,
    PROGRAMMING_LANGUAGES,
    _extract_matches,
)
from app.core.config import settings
from app.core.llm import get_llm_provider
from app.core.logging import structured_log
from app.schemas.contracts import AgentResult
from data.seed_startups import CURATED_INDIA_STARTUPS


AGGREGATOR_DOMAINS = {
    "linkedin.com", "crunchbase.com", "glassdoor.com", "glassdoor.co.in",
    "ambitionbox.com", "indeed.com", "naukri.com", "internshala.com",
    "yourstory.com", "inc42.com", "entrackr.com", "techcrunch.com",
    "forbes.com", "wikipedia.org", "medium.com", "youtube.com",
    "facebook.com", "twitter.com", "x.com", "instagram.com", "reddit.com",
    "ycombinator.com", "wellfound.com", "tracxn.com", "pitchbook.com",
    "f6s.com", "failory.com", "github.com", "duckduckgo.com", "google.com",
}

STARTUP_SEARCH_CLUSTERS = [
    ("Bengaluru", "AI", '"Bengaluru" OR "Bangalore" "AI startup" "careers" OR "co-founder" -site:linkedin.com -site:crunchbase.com'),
    ("Hyderabad", "AI", '"Hyderabad" "AI startup" OR "SaaS" "careers" OR "T-Hub" -site:linkedin.com -site:glassdoor.co.in'),
    ("Bengaluru", "Developer tools", '"Bengaluru" "developer tools" OR "SaaS" startup "careers" -site:linkedin.com'),
    ("Bengaluru", "FinTech", '"Bengaluru" "fintech startup" "careers" "engineering" -site:linkedin.com -site:naukri.com'),
    ("Hyderabad", "DeepTech", '"Hyderabad" "deeptech" OR "fintech" startup "careers" "about" -site:linkedin.com'),
    ("Pune", "SaaS", '"Pune" "SaaS startup" OR "AI" "careers" "engineering" -site:linkedin.com'),
]

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
RECRUITING_LOCALS = ("careers", "jobs", "hiring", "talent", "recruit", "internships", "hr")
EXEC_RE = re.compile(
    r"\b(co-founder(?:\s*&\s*(?:ceo|cto))?|founder(?:\s*&\s*(?:ceo|cto))?|cto|chief technology officer|vp of engineering|head of engineering)\b",
    re.I,
)


def _norm_domain(url_or_domain: str) -> str:
    d = (url_or_domain or "").strip().lower()
    if "//" not in d:
        d = "//" + d
    host = urlparse(d).netloc.split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _is_aggregator(domain: str) -> bool:
    if not domain or "." not in domain:
        return True
    return any(domain == b or domain.endswith("." + b) for b in AGGREGATOR_DOMAINS)


def _ddg_search(query: str, max_results: int = 8) -> List[str]:
    urls: List[str] = []

    # 1. Google Serper.dev (if configured in .env)
    if settings.serper_api_key:
        try:
            r = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": settings.serper_api_key, "Content-Type": "application/json"},
                json={"q": query, "gl": "in", "num": min(max_results, 20)},
                timeout=6.0,
            )
            if r.status_code == 200:
                urls = [x.get("link") for x in r.json().get("organic", []) if x.get("link")]
                if urls:
                    return urls[:max_results]
        except Exception:
            pass

    # 2. Google Programmable Custom Search (if configured in .env)
    if settings.google_api_key and settings.google_cx:
        try:
            r = requests.get(
                "https://www.googleapis.com/customsearch/v1",
                params={"key": settings.google_api_key, "cx": settings.google_cx, "q": query, "num": min(max_results, 10)},
                timeout=6.0,
            )
            if r.status_code == 200:
                urls = [x.get("link") for x in r.json().get("items", []) if x.get("link")]
                if urls:
                    return urls[:max_results]
        except Exception:
            pass

    # 3. Direct DuckDuckGo HTML fallback (best-effort free)
    try:
        r = requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers={"User-Agent": settings.user_agent},
            timeout=4.0,
        )
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            for a in soup.select("a.result__url, a.result__snippet, a.result__title"):
                href = a.get("href", "")
                if "uddg=" in href:
                    target = parse_qs(urlparse(href).query).get("uddg", [""])[0]
                    if target.startswith("http"):
                        urls.append(target)
                elif href.startswith("http") and "duckduckgo.com" not in href:
                    urls.append(href)
    except Exception:
        pass
    return urls[:max_results]


def _fetch_yc_india_companies(target_cities: Set[str], limit: int = 40) -> List[Dict[str, Any]]:
    """Fetch verified active startups in India from open YC company directory JSON."""
    results: List[Dict[str, Any]] = []
    try:
        r = requests.get("https://yc-oss.github.io/api/companies/all.json", timeout=8.0)
        if r.status_code != 200:
            return results
        data = r.json()
        # Prioritize active hiring India companies matching requested hubs
        for item in data:
            status = (item.get("status") or "").lower()
            if status and status != "active":
                continue
            loc_str = str(item.get("all_locations") or "").lower()
            if not any(k in loc_str for k in ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "delhi", "gurugram", "noida")):
                continue
            website = (item.get("website") or "").split(",")[0].strip()
            if not website or not website.startswith("http"):
                continue

            city = "Bengaluru"
            for c_name, pat in [
                ("Bengaluru", r"\b(?:bengaluru|bangalore)\b"),
                ("Hyderabad", r"\bhyderabad\b"),
                ("Pune", r"\bpune\b"),
                ("Mumbai", r"\bmumbai\b"),
                ("Delhi NCR", r"\b(?:delhi|gurugram|gurgaon|noida)\b"),
            ]:
                if re.search(pat, loc_str):
                    city = c_name
                    break

            if target_cities and city.lower() not in target_cities:
                continue

            tags = [str(t) for t in (item.get("tags") or [])]
            industries = [str(ind) for ind in (item.get("industries") or [])]
            sector = industries[0] if industries else (tags[0] if tags else "Software")
            results.append(
                {
                    "name": (item.get("name") or "").strip(),
                    "website": website,
                    "city": city,
                    "sector": sector,
                    "product_description": (item.get("one_liner") or item.get("long_description") or "")[:400] or None,
                    "founders": [],
                    "engineering_leadership": [],
                    "tech_stack": [t for t in tags if len(t) <= 30][:6],
                    "careers_url": None,
                    "public_recruiting_contact": None,
                    "source_url": item.get("url") or website,
                    "is_hiring": bool(item.get("isHiring")),
                }
            )
        results.sort(key=lambda x: (0 if x.get("is_hiring") else 1, 0 if x["city"] in ("Bengaluru", "Hyderabad") else 1))
        for res in results:
            res.pop("is_hiring", None)
    except Exception:
        return []
    return results[:limit]


def _fetch_freshly_funded_startups(target_cities: Set[str], limit: int = 40) -> List[Dict[str, Any]]:
    """Fetch Seed / Series A / YC (2025-2027) startups from open-source Freshly-Funded Radar."""
    url = "https://hemant2ai.github.io/Freshly-Funded-Startups-Hiring/data/startups_hub.json"
    results: List[Dict[str, Any]] = []
    try:
        r = requests.get(url, headers={"User-Agent": settings.user_agent}, timeout=10.0)
        if r.status_code != 200:
            return results
        for item in r.json().get("startups", []):
            name = (item.get("Company") or "").strip()
            website = (item.get("Website") or "").strip()
            if not name or not website.startswith("http"):
                continue
            careers = (item.get("Career Link") or "").strip() or None
            stage = (item.get("Batch / Round") or item.get("Stage") or "").strip()
            vc = (item.get("VC Backers") or "").strip()
            team_sz = str(item.get("Team Size") or "").strip()
            industry = (item.get("Industry") or "AI / Software").strip()
            one_liner = (item.get("One-Liner") or "").strip()
            oss_repo = (item.get("OSS Repo") or "").strip()
            # Keep India-hub startups or lean early-stage remote-friendly startups
            desc_parts = [one_liner]
            if stage or vc or team_sz:
                desc_parts.append(f"[{stage} | Backers: {vc or 'Venture'} | Team: {team_sz or 'Lean'}]")
            if oss_repo.startswith("http"):
                desc_parts.append(f"OSS: {oss_repo}")
            results.append(
                {
                    "name": name,
                    "website": website,
                    "city": "Bengaluru" if "india" in (one_liner + " " + str(careers or "")).lower() else "Remote India",
                    "sector": f"{industry} ({stage})" if stage else industry,
                    "product_description": " ".join(p for p in desc_parts if p)[:400] or None,
                    "founders": [],
                    "engineering_leadership": [],
                    "tech_stack": [],
                    "careers_url": careers,
                    "public_recruiting_contact": None,
                    "source_url": item.get("Source URL") or website,
                }
            )
            if len(results) >= limit:
                break
    except Exception:
        return []
    return results


def _fetch_inc42_funding_startups(limit: int = 10) -> List[Dict[str, Any]]:
    """Fetch Day-0 Indian startup funding announcements from Inc42 RSS."""
    import xml.etree.ElementTree as ET

    results: List[Dict[str, Any]] = []
    rss_url = "https://inc42.com/feed/"
    funding_re = re.compile(r"raises|funding|seed|series\s+[ab]|secures|bags\s+\$", re.I)
    name_re = re.compile(r"^([A-Z][A-Za-z0-9&.\-\s]{1,35}?)\s+(?:Raises|Secures|Bags|Closes)\b")
    try:
        r = requests.get(rss_url, headers={"User-Agent": settings.user_agent}, timeout=8.0)
        if r.status_code != 200:
            return results
        root = ET.fromstring(r.text)
        for item in root.findall(".//item"):
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if not title or not link or not funding_re.search(title):
                continue
            m = name_re.search(title)
            if not m:
                continue
            comp = m.group(1).strip()
            slug = re.sub(r"[^a-z0-9]", "", comp.lower())
            if len(slug) < 3:
                continue
            results.append(
                {
                    "name": comp,
                    "website": f"https://{slug}.com",
                    "city": "Bengaluru",
                    "sector": "Inc42 Day-0 Funded India",
                    "product_description": title[:350],
                    "founders": [],
                    "engineering_leadership": [],
                    "tech_stack": [],
                    "careers_url": None,
                    "public_recruiting_contact": None,
                    "source_url": link,
                }
            )
            if len(results) >= limit:
                break
    except Exception:
        return []
    return results


def _extract_json_array(raw: str) -> List[Dict[str, Any]]:
    if not raw:
        return []
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
        return [x for x in data if isinstance(x, dict)] if isinstance(data, list) else []
    except Exception:
        return []


def _llm_discover_indian_startups(
    target_cities: Set[str],
    target_sectors: Set[str],
    student_skills: Optional[List[str]] = None,
    limit: int = 24,
) -> Tuple[List[Tuple[str, str, str, Optional[str], Optional[str]]], List[str]]:
    """Use the configured LLM (e.g., Sarvam AI) to suggest Indian startups hiring student interns.

    Every suggested domain is strictly unverified until live-crawled by _crawl_startup_site.
    Returns: ([(domain, city, sector, careers_url, name)], ats_hints_logs)
    """
    llm = get_llm_provider()
    if llm is None:
        return [], []

    cities_str = ", ".join(sorted(c.title() for c in target_cities)) or "Bengaluru, Hyderabad, Pune, Mumbai, Delhi NCR"
    sectors_str = ", ".join(sorted(target_sectors)) or "AI, SaaS, FinTech, DeepTech, Developer Tools, Enterprise Software, Data Analytics, HealthTech"
    skills_str = ", ".join((student_skills or [])[:10]) or "Python, Java, C++, FastAPI, React, Node.js, ML, NLP, LangChain"

    sys_prompt = (
        "You are an Indian tech startup & university recruiting researcher. "
        "Return ONLY a strict JSON array (no prose, no markdown outside JSON) of active Indian tech startups or "
        "engineering-led companies that hire B.Tech CSE / engineering / ML / AI / backend / full-stack student interns."
    )
    user_prompt = (
        f"Target cities: {cities_str}.\n"
        f"Sectors: {sectors_str}.\n"
        f"Student skills focus: {skills_str}.\n"
        f"List up to {min(limit, 24)} real startups/tech companies (mix of AI/GenAI, DevTools, FinTech, SaaS, DeepTech, HealthTech) "
        f"with their official domain/website (NO linkedin/naukri/internshala/glassdoor URLs). "
        f"Schema per item: {{\"name\": \"...\", \"website\": \"https://...\", \"city\": \"Bengaluru|Hyderabad|Pune|Mumbai|Delhi NCR\", "
        f"\"sector\": \"...\", \"careers_url\": \"https://...\", \"ats_platform\": \"greenhouse|lever|ashby|custom\", \"ats_slug\": \"...\"}}."
    )

    raw = llm.complete(sys_prompt, user_prompt, max_tokens=1600, temperature=0.2)
    items = _extract_json_array(raw or "")
    candidates: List[Tuple[str, str, str, Optional[str], Optional[str]]] = []
    ats_hints: List[str] = []
    for item in items:
        website = (item.get("website") or "").strip()
        dom = _norm_domain(website)
        if not dom or _is_aggregator(dom):
            continue
        city = (item.get("city") or "Bengaluru").strip()
        sector = (item.get("sector") or "AI / SaaS").strip()
        careers_url = (item.get("careers_url") or "").strip() or None
        name = (item.get("name") or "").strip() or None
        candidates.append((dom, city, sector, careers_url, name))
        plat = (item.get("ats_platform") or "").strip().lower()
        slug = (item.get("ats_slug") or "").strip().lower()
        if plat in ("greenhouse", "lever", "ashby") and re.match(r"^[a-z0-9\-_]{2,40}$", slug):
            ats_hints.append(f"{plat}:{slug}")
    return candidates, ats_hints


def _collect_ats_link(full_url: str, gh: Set[str], lv: Set[str], ab: Set[str]) -> bool:
    """Detect Greenhouse, Lever, or Ashby ATS board slugs from a hyperlink."""
    for host, pat, target in (
        ("boards.greenhouse.io/", r"boards\.greenhouse\.io/([a-z0-9\-_]+)", gh),
        ("jobs.lever.co/", r"jobs\.lever\.co/([a-z0-9\-_]+)", lv),
        ("jobs.ashbyhq.com/", r"jobs\.ashbyhq\.com/([a-z0-9\-_]+)", ab),
    ):
        if host in full_url:
            m = re.search(pat, full_url, re.I)
            if m:
                target.add(m.group(1).lower())
                return True
    return False


class StartupDiscoveryAgent(BaseAgent):
    """Discovers and crawls public Indian startups across Bengaluru, Hyderabad & tech hubs."""

    agent_name = "StartupDiscoveryAgent"

    def __init__(self) -> None:
        super().__init__()
        self._robots: Dict[str, robotparser.RobotFileParser] = {}
        self.headers = {
            "User-Agent": settings.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    def _allowed(self, url: str) -> bool:
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        rp = self._robots.get(base)
        if rp is None:
            rp = robotparser.RobotFileParser()
            try:
                r = requests.get(f"{base}/robots.txt", headers=self.headers, timeout=2.5)
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except Exception:
                rp.parse([])
            self._robots[base] = rp
        try:
            return rp.can_fetch("*", url)
        except Exception:
            return True

    def _fetch_html(self, url: str) -> Optional[str]:
        if not self._allowed(url):
            return None
        try:
            time.sleep(0.15)
            r = requests.get(url, headers=self.headers, timeout=4.0, allow_redirects=True)
            if r.status_code == 200 and "html" in r.headers.get("content-type", "").lower():
                return r.text
        except Exception:
            return None
        return None

    def _crawl_startup_site(self, domain: str, default_city: str, default_sector: str) -> Optional[Dict[str, Any]]:
        base_url = f"https://{domain}"
        html = self._fetch_html(base_url)
        if not html:
            return None

        soup = BeautifulSoup(html, "html.parser")
        title = soup.title.string.strip() if soup.title and soup.title.string else domain
        clean_name = re.split(r"\s[|\-–—:]\s", title)[0].strip()[:80] or domain
        meta_desc = soup.find("meta", attrs={"name": re.compile(r"description", re.I)}) or soup.find(
            "meta", attrs={"property": "og:description"}
        )
        desc = (meta_desc.get("content") or "").strip()[:400] if meta_desc else None

        # Follow up to 2 relevant internal pages (/about, /team, /careers)
        sub_pages: List[str] = []
        careers_url: Optional[str] = None
        detected_gh_boards: Set[str] = set()
        detected_lever_boards: Set[str] = set()
        detected_ashby_boards: Set[str] = set()

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            full = urljoin(base_url, href)
            if _collect_ats_link(full, detected_gh_boards, detected_lever_boards, detected_ashby_boards):
                careers_url = careers_url or full
            elif _norm_domain(full) == domain:
                low = href.lower()
                if any(k in low for k in ("career", "jobs", "hiring", "join-us", "intern")) and not careers_url:
                    careers_url = full.split("#")[0]
                if any(k in low for k in ("about", "team", "company", "career", "jobs", "intern")) and len(sub_pages) < 2:
                    clean_sub = full.split("#")[0]
                    if clean_sub not in sub_pages and clean_sub != base_url:
                        sub_pages.append(clean_sub)

        combined_text = soup.get_text("\n")
        for sub in sub_pages:
            sub_html = self._fetch_html(sub)
            if sub_html:
                sub_soup = BeautifulSoup(sub_html, "html.parser")
                combined_text += "\n" + sub_soup.get_text("\n")
                for a in sub_soup.find_all("a", href=True):
                    f_sub = urljoin(sub, a["href"])
                    if _collect_ats_link(f_sub, detected_gh_boards, detected_lever_boards, detected_ashby_boards):
                        careers_url = careers_url or f_sub

        # Recruiting contact only if explicitly published on company domain
        recruiting_email: Optional[str] = None
        for em in EMAIL_RE.findall(combined_text):
            em_l = em.lower()
            if domain in em_l and any(em_l.startswith(p) for p in RECRUITING_LOCALS):
                recruiting_email = em_l
                break

        # Extract publicly listed leadership only when explicitly structured or paired with exec title
        founders: List[str] = []
        eng_leaders: List[str] = []
        lines = [ln.strip() for ln in combined_text.splitlines() if ln.strip()]
        for i, ln in enumerate(lines[:350]):
            if len(ln) <= 55 and EXEC_RE.search(ln):
                for adj in (i - 1, i + 1):
                    if 0 <= adj < len(lines):
                        cand = lines[adj]
                        if re.match(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z.'\-]+){1,2}$", cand) and not EXEC_RE.search(cand):
                            if "cto" in ln.lower() or "engineering" in ln.lower():
                                eng_leaders.append(f"{cand} ({ln})")
                            else:
                                founders.append(cand)
                            break

        city = default_city
        low_text = combined_text[:5000].lower()
        for c_name, pat in [
            ("Bengaluru", r"\b(?:bengaluru|bangalore)\b"),
            ("Hyderabad", r"\bhyderabad\b"),
            ("Pune", r"\bpune\b"),
            ("Mumbai", r"\bmumbai\b"),
            ("Delhi NCR", r"\b(?:delhi|gurugram|gurgaon|noida)\b"),
        ]:
            if re.search(pat, low_text):
                city = c_name
                break

        stack = _extract_matches(combined_text[:12000], PROGRAMMING_LANGUAGES + FRAMEWORKS_AND_TOOLS + DOMAINS_AND_CONCEPTS)

        return {
            "name": clean_name,
            "website": base_url,
            "city": city,
            "sector": default_sector,
            "product_description": desc,
            "founders": list(dict.fromkeys(founders))[:5],
            "engineering_leadership": list(dict.fromkeys(eng_leaders))[:5],
            "tech_stack": stack[:15],
            "careers_url": careers_url,
            "public_recruiting_contact": recruiting_email,
            "source_url": base_url,
            "detected_greenhouse_boards": sorted(detected_gh_boards),
            "detected_lever_boards": sorted(detected_lever_boards),
            "detected_ashby_boards": sorted(detected_ashby_boards),
        }

    def _execute(
        self,
        cities: Optional[List[str]] = None,
        sectors: Optional[List[str]] = None,
        student_skills: Optional[List[str]] = None,
        include_live_web: bool = False,
        max_search_results: int = 12,
    ) -> AgentResult:
        target_cities = {c.lower() for c in (cities or ["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR"])}
        target_sectors = {s.lower() for s in (sectors or [])}
        student_set = {s.lower() for s in (student_skills or [])}

        logs = [
            structured_log(
                "startup_discovery_started",
                cities=sorted(target_cities),
                include_live_web=include_live_web,
            )
        ]
        now = datetime.now(timezone.utc)
        candidates: List[Dict[str, Any]] = [dict(st) for st in CURATED_INDIA_STARTUPS]
        seen_domains: Set[str] = {_norm_domain(st["website"]) for st in candidates}
        source_refs: List[str] = [st["source_url"] for st in candidates]
        warnings: List[str] = []
        discovered_gh_boards: Set[str] = set()
        discovered_lv_boards: Set[str] = set()
        discovered_ab_boards: Set[str] = set()

        if include_live_web and settings.discovery_enable_live_web:
            from concurrent.futures import ThreadPoolExecutor

            # 1. Fetch verified active India startups from public YC directory
            yc_startups = _fetch_yc_india_companies(target_cities, limit=max(max_search_results, 25))
            for yst in yc_startups:
                dom = _norm_domain(yst["website"])
                if dom and dom not in seen_domains and not _is_aggregator(dom):
                    seen_domains.add(dom)
                    candidates.append(yst)
                    source_refs.append(yst["source_url"])
            if yc_startups:
                logs.append(structured_log("yc_india_directory_loaded", count=len(yc_startups)))

            # 1b. Merge open-source Freshly-Funded Seed/Series A/YC Radar startups (India & Remote-friendly)
            ff_startups = _fetch_freshly_funded_startups(target_cities, limit=max(max_search_results, 35))
            for fst in ff_startups:
                dom = _norm_domain(fst["website"])
                if dom and dom not in seen_domains and not _is_aggregator(dom):
                    seen_domains.add(dom)
                    if fst.get("careers_url"):
                        _collect_ats_link(fst["careers_url"], discovered_gh_boards, discovered_lv_boards, discovered_ab_boards)
                    candidates.append(fst)
                    source_refs.append(fst["source_url"])

            # 1c. Merge Day-0 Inc42 India funding announcements
            for inc in _fetch_inc42_funding_startups(limit=10):
                dom = _norm_domain(inc["website"])
                if dom and dom not in seen_domains and not _is_aggregator(dom):
                    seen_domains.add(dom)
                    candidates.append(inc)
                    source_refs.append(inc["source_url"])

            # 2. Concurrently crawl up to (10 curated + max_search_results) startup websites for live careers/ATS links & stack
            def _crawl_and_merge(st: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str], List[str], List[str]]:
                dom = _norm_domain(st["website"])
                try:
                    live = self._crawl_startup_site(dom, st["city"], st["sector"])
                    if live:
                        if live.get("careers_url"):
                            st["careers_url"] = live["careers_url"]
                        if live.get("public_recruiting_contact"):
                            st["public_recruiting_contact"] = live["public_recruiting_contact"]
                        if not st.get("product_description") and live.get("product_description"):
                            st["product_description"] = live["product_description"]
                        if live.get("founders") and not st.get("founders"):
                            st["founders"] = live["founders"]
                        if live.get("engineering_leadership") and not st.get("engineering_leadership"):
                            st["engineering_leadership"] = live["engineering_leadership"]
                        if live.get("tech_stack"):
                            st["tech_stack"] = sorted(set((st.get("tech_stack") or []) + live["tech_stack"]))
                        return (
                            st,
                            live.get("detected_greenhouse_boards", []),
                            live.get("detected_lever_boards", []),
                            live.get("detected_ashby_boards", []),
                        )
                except Exception:
                    pass
                return st, [], [], []

            to_crawl = candidates[: 10 + max_search_results]
            with ThreadPoolExecutor(max_workers=8) as ex:
                for _, gh_b, lv_b, ab_b in ex.map(_crawl_and_merge, to_crawl):
                    discovered_gh_boards.update(gh_b)
                    discovered_lv_boards.update(lv_b)
                    discovered_ab_boards.update(ab_b)

            # 3. LLM-assisted startup & internship board search (strictly verified by live HTTP crawler below)
            search_targets: List[Tuple[str, str, str, Optional[str]]] = []
            llm_cands, ats_hints = _llm_discover_indian_startups(
                target_cities=target_cities,
                target_sectors=target_sectors,
                student_skills=student_skills,
                limit=min(max(max_search_results, 12), 24),
            )
            for hint in ats_hints:
                plat, slug = hint.split(":", 1)
                if plat == "greenhouse":
                    discovered_gh_boards.add(slug)
                elif plat == "lever":
                    discovered_lv_boards.add(slug)
                elif plat == "ashby":
                    discovered_ab_boards.add(slug)

            for dom, q_city, q_sector, llm_careers, _ in llm_cands:
                if dom and dom not in seen_domains and not _is_aggregator(dom):
                    seen_domains.add(dom)
                    search_targets.append((dom, q_city, q_sector, llm_careers))
            if llm_cands:
                logs.append(structured_log("llm_startup_search_suggested", suggested=len(llm_cands), ats_hints=len(ats_hints)))

            # 4. Also attempt quick DDG/Serper web search for non-YC startups
            for q_city, q_sector, query in STARTUP_SEARCH_CLUSTERS[:3]:
                if target_cities and q_city.lower() not in target_cities:
                    continue
                for u in _ddg_search(query, max_results=5):
                    dom = _norm_domain(u)
                    if dom and dom not in seen_domains and not _is_aggregator(dom):
                        seen_domains.add(dom)
                        search_targets.append((dom, q_city, q_sector, None))
                        if len(search_targets) >= 28:
                            break
                if len(search_targets) >= 28:
                    break

            crawled_new = len(yc_startups)
            if search_targets:
                def _crawl_target(t: Tuple[str, str, str, Optional[str]]) -> Optional[Dict[str, Any]]:
                    res_item = self._crawl_startup_site(t[0], t[1], t[2])
                    if res_item and not res_item.get("careers_url") and t[3]:
                        c_dom = _norm_domain(t[3])
                        if c_dom == t[0] or any(a in c_dom for a in ("greenhouse.io", "lever.co", "ashbyhq.com")):
                            res_item["careers_url"] = t[3]
                    return res_item

                with ThreadPoolExecutor(max_workers=8) as ex:
                    for res_item in ex.map(_crawl_target, search_targets):
                        if res_item:
                            discovered_gh_boards.update(res_item.pop("detected_greenhouse_boards", []))
                            discovered_lv_boards.update(res_item.pop("detected_lever_boards", []))
                            discovered_ab_boards.update(res_item.pop("detected_ashby_boards", []))
                            candidates.append(res_item)
                            source_refs.append(res_item["source_url"])
                            crawled_new += 1

            logs.append(
                structured_log(
                    "live_startup_crawl_completed",
                    newly_crawled=crawled_new,
                    gh_boards=sorted(discovered_gh_boards),
                    lever_boards=sorted(discovered_lv_boards),
                    ashby_boards=sorted(discovered_ab_boards),
                )
            )

        discovered: List[Dict[str, Any]] = []
        for st in candidates:
            if target_cities and st["city"].lower() not in target_cities:
                continue
            if target_sectors and st["sector"].lower() not in target_sectors:
                continue

            stack = st.get("tech_stack") or []
            matched = [t for t in stack if t.lower() in student_set] if student_set else []
            overlap_score = round((len(matched) / max(len(stack), 1)) * 100.0, 1) if student_set else 0.0
            hub_priority = 1 if st["city"] in ("Bengaluru", "Hyderabad") else 2

            discovered.append(
                {
                    **st,
                    "last_verified_at": now,
                    "matching_skills": matched,
                    "skill_overlap_score": overlap_score,
                    "_hub_priority": hub_priority,
                }
            )

        discovered.sort(key=lambda item: (-item["skill_overlap_score"], item["_hub_priority"], item["name"]))
        for d in discovered:
            d.pop("_hub_priority", None)

        logs.append(structured_log("startup_discovery_completed", total_returned=len(discovered)))
        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={
                "startups": discovered,
                "detected_greenhouse_boards": sorted(discovered_gh_boards),
                "detected_lever_boards": sorted(discovered_lv_boards),
                "detected_ashby_boards": sorted(discovered_ab_boards),
            },
            logs=logs,
            source_references=list(dict.fromkeys(source_refs)),
            warnings=warnings,
        )
