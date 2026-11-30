#!/usr/bin/env python3
"""CampusHire AI CLI Runner — Live Company & Opportunity Web Scraper + Verification.

Similar to secvault_agent.py: crawls real startup websites, extracts founders/CTOs,
careers URLs, public recruiting emails, tech stacks, and fetches live open internships/jobs
from Greenhouse, Lever, DuckDuckGo search, and official career pages into campushire.db.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.agents.orchestrator import CentralOrchestrator
from app.core.config import DATA_DIR
from app.core.database import SessionLocal, init_db
from app.models.entities import Job, Startup
from app.services.demo_profiles import build_bandari_shaurya_pdf_bytes
from app.services.resume_extractors import extract_text_from_bytes


def main() -> int:
    ap = argparse.ArgumentParser(description="CampusHire AI Live Company & Job Scraper")
    ap.add_argument("--cities", nargs="+", default=["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Remote India"])
    ap.add_argument("--max-new-startups", type=int, default=12)
    ap.add_argument("--live", action="store_true", default=True, help="Scrape live websites & ATS APIs")
    ap.add_argument("--export-csv", action="store_true", help="Export updated startups and jobs CSVs")
    args = ap.parse_args()

    init_db()
    db = SessionLocal()
    try:
        orch = CentralOrchestrator(db)
        if db.query(Startup).count() == 0:
            pdf_bytes = build_bandari_shaurya_pdf_bytes()
            text, ext = extract_text_from_bytes(pdf_bytes, "bandari_shaurya_resume.pdf")
            orch.ingest_resume(text, "bandari_shaurya_resume.pdf", ext)

        print("1) Discovering & live-crawling startups across Bengaluru, Hyderabad & Indian hubs...", flush=True)
        startups = orch.discover_startups(
            cities=[c for c in args.cities if c.lower() != "remote india"],
            include_live_web=args.live,
            max_search_results=args.max_new_startups,
        )
        print(f"   -> Total indexed/updated startups: {len(startups)}", flush=True)

        career_pages = [
            {"company_name": s["name"], "careers_url": s["careers_url"], "city": s["city"]}
            for s in startups
            if s.get("careers_url")
        ]
        print("2) Discovering & verifying live open roles (Greenhouse, Lever, Career Pages, Search)...", flush=True)
        disc = orch.discover_and_verify_jobs(
            cities=args.cities,
            greenhouse_boards=getattr(orch, "_last_detected_gh_boards", []),
            lever_boards=getattr(orch, "_last_detected_lv_boards", []),
            ashby_boards=getattr(orch, "_last_detected_ab_boards", []),
            career_pages=career_pages[:25] if args.live else [],
            include_live_web=args.live,
            include_curated_seeds=True,
            check_live_urls=False,
        )
        print(
            f"   -> Discovered={disc['discovered_count']} | New={disc['newly_saved_count']} "
            f"| Verified={disc['verified_count']} | Listed={disc['listed_count']} "
            f"| Expired={disc['expired_count']} | Suspicious={disc['suspicious_flagged_count']}",
            flush=True,
        )

        print("3) Re-computing Bandari Shaurya job matches...", flush=True)
        matches = orch.compute_matches()
        print(f"   -> Ranked {len(matches)} matches (Top score: {matches[0].total_score if matches else 0}%)", flush=True)

        if args.export_csv:
            st_csv = DATA_DIR / "startups_live.csv"
            with st_csv.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Name", "City", "Sector", "Website", "Careers URL", "Recruiting Email", "Founders", "Tech Stack", "Last Verified"])
                for s in db.query(Startup).all():
                    w.writerow([
                        s.name, s.city, s.sector, s.website, s.careers_url or "",
                        s.public_recruiting_contact or "", "; ".join(s.founders or []),
                        "; ".join(s.tech_stack or []), s.last_verified_at,
                    ])
            jb_csv = DATA_DIR / "jobs_live.csv"
            with jb_csv.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Company", "Title", "Role Category", "Location", "Platform", "Status", "Skills", "Apply URL", "Last Verified"])
                for j in db.query(Job).all():
                    w.writerow([
                        j.company_name, j.title, j.role_category, j.location, j.source_platform,
                        j.verification_status, "; ".join(j.required_skills or []), j.application_url, j.last_verified_at,
                    ])
            print(f"   -> Exported CSVs: {st_csv.name}, {jb_csv.name}", flush=True)
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
