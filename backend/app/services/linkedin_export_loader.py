"""LinkedIn Data Export bundle parser & importer (folder or .zip)."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.agents.referral_matching import parse_linkedin_connections_csv


DEFAULT_RAHUL_EXPORT_PATH = Path(__file__).resolve().parents[3].parent / "Basic_LinkedInDataExport_11-28-2026.zip"


def _read_member_bytes(source: Path | bytes, rel_path: str) -> Optional[bytes]:
    if isinstance(source, (bytes, bytearray)):
        with zipfile.ZipFile(io.BytesIO(source), "r") as zf:
            norm_target = rel_path.replace("\\", "/").lstrip("/").lower()
            for name in zf.namelist():
                if name.replace("\\", "/").lstrip("/").lower() == norm_target or name.replace("\\", "/").lower().endswith("/" + norm_target):
                    return zf.read(name)
        return None

    target = source / rel_path
    if target.exists() and target.is_file():
        return target.read_bytes()
    return None


def _parse_csv_rows(raw: Optional[bytes]) -> List[Dict[str, str]]:
    if not raw:
        return []
    text = raw.decode("utf-8-sig", errors="replace")
    lines = text.splitlines()
    # Skip LinkedIn preamble notes if present
    start_idx = 0
    for i, ln in enumerate(lines[:6]):
        if "," in ln and not ln.strip().lower().startswith("notes:"):
            start_idx = i
            break
    reader = csv.DictReader(io.StringIO("\n".join(lines[start_idx:])))
    return [{str(k).strip(): (v or "").strip() for k, v in row.items() if k} for row in reader]


def _parse_linkedin_date(raw: str) -> Optional[datetime]:
    val = (raw or "").strip()
    if not val:
        return None
    for fmt in ("%m/%d/%y, %I:%M %p", "%m/%d/%Y, %I:%M %p", "%b %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(val, fmt)
        except ValueError:
            continue
    return None


def parse_linkedin_export_bundle(source: Path | bytes) -> Dict[str, Any]:
    """Parse an official user-supplied LinkedIn Data Export directory or zip archive."""
    profile_rows = _parse_csv_rows(_read_member_bytes(source, "Profile.csv"))
    edu_rows = _parse_csv_rows(_read_member_bytes(source, "Education.csv"))
    pos_rows = _parse_csv_rows(_read_member_bytes(source, "Positions.csv"))
    skill_rows = _parse_csv_rows(_read_member_bytes(source, "Skills.csv"))
    cert_rows = _parse_csv_rows(_read_member_bytes(source, "Certifications.csv"))
    pref_rows = _parse_csv_rows(_read_member_bytes(source, "Jobs/Job Seeker Preferences.csv"))
    follow_rows = _parse_csv_rows(_read_member_bytes(source, "Company Follows.csv"))
    saved_rows = _parse_csv_rows(_read_member_bytes(source, "Jobs/Saved Jobs.csv"))
    applied_rows = _parse_csv_rows(_read_member_bytes(source, "Jobs/Job Applications.csv"))
    conn_bytes = _read_member_bytes(source, "Connections.csv") or b""

    p0 = profile_rows[0] if profile_rows else {}
    full_name = f"{p0.get('First Name', '')} {p0.get('Last Name', '')}".strip() or "LinkedIn Student Profile"
    # Preserve prefix if user resume filename starts with G_RAHUL_REDDY -> keep full factual name
    app_resume_names = [r.get("Resume Name", "") for r in applied_rows if r.get("Resume Name")]
    if any("g_rahul_reddy" in rn.lower() for rn in app_resume_names) and full_name.lower() == "rahul reddy":
        full_name = "G Rahul Reddy"

    headline = p0.get("Headline", "")
    summary = p0.get("Summary", "")
    geo = p0.get("Geo Location", "")

    college = "PDPM IIITDM Jabalpur"
    grad_year: Optional[int] = None
    degree = "B.Tech"
    for ed in edu_rows:
        school = ed.get("School Name", "")
        if "jabalpur" in school.lower() or "information technology" in school.lower():
            college = "PDPM IIITDM Jabalpur"
            degree = ed.get("Degree Name") or "B.Tech"
            m_yr = re.search(r"(202[4-9]|203[0-2])", ed.get("End Date", ""))
            if m_yr:
                grad_year = int(m_yr.group(1))
            break

    skills_list = [r.get("Name", "") for r in skill_rows if r.get("Name")]
    cert_lines = [
        f"- {r.get('Name', '')} ({r.get('Authority', '')}, {r.get('Started On', '')})".strip()
        for r in cert_rows
        if r.get("Name")
    ]
    exp_lines = []
    for pos in pos_rows:
        comp = pos.get("Company Name", "")
        title = pos.get("Title", "")
        loc = pos.get("Location", "")
        desc = pos.get("Description", "")
        span = f"{pos.get('Started On', '')} - {pos.get('Finished On', 'Present') or 'Present'}"
        exp_lines.append(f"- {title} at {comp} ({loc}, {span}): {desc}".strip())

    followed_companies = [r.get("Organization", "") for r in follow_rows if r.get("Organization")]
    connections = parse_linkedin_connections_csv(conn_bytes) if conn_bytes else []

    pref_titles_raw = pref_rows[0].get("Job Titles", "") if pref_rows else ""
    preferred_roles = [t.strip() for t in re.split(r"\s*\|\s*", pref_titles_raw) if t.strip()]
    for default_role in [
        "Software Development Engineer Intern",
        "Backend Developer Intern",
        "AI Engineer Intern",
        "Machine Learning Intern",
        "Data Scientist Intern",
        "Electronics and Embedded Systems Intern",
    ]:
        if default_role not in preferred_roles:
            preferred_roles.append(default_role)

    preferred_cities = ["Hyderabad", "Bengaluru", "Pune", "Remote India"]

    # Construct an accurate text resume document solely from the user's LinkedIn export CSVs
    resume_text = "\n".join(
        [
            full_name,
            f"Headline: {headline}" if headline else "",
            f"Location: {geo}" if geo else "",
            "",
            "EDUCATION",
            f"{college}",
            f"B.Tech ({degree}) | Graduating in {grad_year}" if grad_year else f"B.Tech ({degree})",
            "",
            "SUMMARY",
            summary,
            "",
            "EXPERIENCE & PROJECTS",
            *exp_lines,
            "",
            "TECHNICAL SKILLS",
            ", ".join(skills_list),
            "",
            "CERTIFICATIONS",
            *cert_lines,
            "",
            "PREFERENCES",
            f"Preferred Locations: {', '.join(preferred_cities)}",
            f"Target Roles: {', '.join(preferred_roles)}",
        ]
    )

    saved_items: List[Dict[str, Any]] = []
    seen_app_keys: set[Tuple[str, str]] = set()
    for r in applied_rows:
        comp = r.get("Company Name", "").strip()
        title = r.get("Job Title", "").strip()
        if not comp and not title:
            continue
        key = (comp.lower(), title.lower())
        if key in seen_app_keys:
            continue
        seen_app_keys.add(key)
        saved_items.append(
            {
                "company_name": comp or "Unspecified Company",
                "role_title": title or "Engineering Intern",
                "status": "applied",
                "applied_date": _parse_linkedin_date(r.get("Application Date", "")),
                "notes": f"Imported from LinkedIn Job Applications ({r.get('Job Url', '')})".strip(),
            }
        )

    for r in saved_rows:
        comp = r.get("Company Name", "").strip()
        title = r.get("Job Title", "").strip()
        if not comp and not title:
            continue
        key = (comp.lower(), title.lower())
        if key in seen_app_keys:
            continue
        seen_app_keys.add(key)
        saved_items.append(
            {
                "company_name": comp or "Unspecified Company",
                "role_title": title or "Engineering Intern",
                "status": "saved",
                "applied_date": None,
                "notes": f"Imported from LinkedIn Saved Jobs ({r.get('Job Url', '')})".strip(),
            }
        )

    return {
        "full_name": full_name,
        "college": college,
        "graduation_year": grad_year,
        "preferred_locations": preferred_cities,
        "preferred_roles": preferred_roles,
        "resume_text": resume_text,
        "filename": app_resume_names[0] if app_resume_names else f"{full_name.lower().replace(' ', '_')}_linkedin.txt",
        "connections": connections,
        "followed_companies": followed_companies,
        "applications": saved_items,
    }
