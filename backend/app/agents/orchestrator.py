"""Central Agent Orchestrator coordinating all 8 CampusHire AI agents and 12-step automation workflow."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.agents.application_tracker import ApplicationTrackingAgent
from app.agents.job_discovery import JobDiscoveryAgent
from app.agents.job_matching import JobMatchingAgent
from app.agents.outreach_copilot import OutreachGenerationAgent
from app.agents.referral_matching import ReferralMatchingAgent, parse_linkedin_connections_csv
from app.agents.resume_parser import ResumeParserAgent
from app.agents.startup_discovery import StartupDiscoveryAgent
from app.agents.verification import VerificationAgent
from app.services.linkedin_export_loader import parse_linkedin_export_bundle
from app.models.entities import (
    AgentRun,
    Application,
    Job,
    JobMatch,
    JobVerification,
    LinkedInConnection,
    OutreachDraft,
    ReferralMatch,
    Resume,
    Startup,
    Student,
)
from app.schemas.contracts import AgentResult


class CentralOrchestrator:
    """Coordinates all 8 specialized agents with structured audit persistence."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.resume_agent = ResumeParserAgent()
        self.discovery_agent = JobDiscoveryAgent()
        self.verification_agent = VerificationAgent()
        self.matching_agent = JobMatchingAgent()
        self.startup_agent = StartupDiscoveryAgent()
        self.referral_agent = ReferralMatchingAgent()
        self.outreach_agent = OutreachGenerationAgent()
        self.tracker_agent = ApplicationTrackingAgent()

    def _record_run(self, result: AgentResult, summary: str) -> None:
        run = AgentRun(
            agent_name=result.agent_name,
            status=result.status,
            summary=summary,
            logs=result.logs,
            source_references=result.source_references,
            duration_ms=result.duration_ms,
        )
        self.db.add(run)
        self.db.commit()

    def _get_active_resume(self, resume_id: Optional[str] = None) -> Resume:
        if resume_id:
            r = self.db.query(Resume).filter(Resume.id == resume_id).first()
            if not r:
                raise KeyError(f"Resume {resume_id} not found")
            return r
        r = self.db.query(Resume).order_by(Resume.created_at.desc()).first()
        if not r:
            raise KeyError("No resume uploaded yet. Upload a resume or load the demo profile first.")
        return r

    # ── Phase 1 ───────────────────────────────────────────────────────────────
    def ingest_resume(
        self,
        raw_text: str,
        filename: str,
        file_type: str,
        student_name: Optional[str] = None,
        college: Optional[str] = None,
        graduation_year: Optional[int] = None,
        preferred_locations: Optional[List[str]] = None,
        student_id: Optional[str] = None,
    ) -> Resume:
        res = self.resume_agent.run_with_retry(
            raw_text=raw_text,
            filename=filename,
            override_name=student_name,
            override_college=college,
            override_grad_year=graduation_year,
            override_locations=preferred_locations,
        )
        if res.status == "failed":
            self._record_run(res, "Resume parsing failed")
            raise RuntimeError("; ".join(res.warnings))

        profile = res.data["structured_profile"]
        resolved_name = profile.get("full_name") or student_name or "Student Candidate"
        resolved_email = profile.get("email")

        student: Optional[Student] = None
        if student_id:
            student = self.db.query(Student).filter(Student.id == student_id).first()
        if not student and resolved_email:
            student = self.db.query(Student).filter(Student.email == resolved_email).first()
        if not student:
            student = (
                self.db.query(Student)
                .filter(Student.full_name == resolved_name, Student.college == profile.get("institution"))
                .first()
            )
        if not student:
            student = Student(
                full_name=resolved_name,
                email=resolved_email,
                college=profile.get("institution"),
                degree=profile.get("degree"),
                branch=profile.get("branch"),
                graduation_year=profile.get("graduation_year"),
                preferred_locations=profile.get("preferred_locations") or [],
                preferred_roles=profile.get("target_roles") or [],
            )
            self.db.add(student)
            self.db.flush()

        resume = Resume(
            student_id=student.id,
            filename=filename,
            file_type=file_type,
            raw_text=raw_text,
            structured_profile=profile,
            embedding_vector=res.data["embedding_vector"],
            embedding_provider=res.data["embedding_provider"],
            parser_warnings=res.data["parser_warnings"],
        )
        self.db.add(resume)
        self.db.commit()
        self.db.refresh(resume)
        self._record_run(res, f"Parsed resume {filename} for {resolved_name}")
        return resume

    # ── Phase 2 ───────────────────────────────────────────────────────────────
    def discover_and_verify_jobs(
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
        check_live_urls: bool = False,
    ) -> Dict[str, Any]:
        disc_res = self.discovery_agent.run_with_retry(
            cities=cities,
            roles=roles,
            greenhouse_boards=greenhouse_boards,
            lever_boards=lever_boards,
            ashby_boards=ashby_boards,
            career_pages=career_pages,
            include_live_web=include_live_web,
            include_curated_seeds=include_curated_seeds,
            max_per_source=max_per_source,
        )
        self._record_run(disc_res, f"Discovered {len(disc_res.data.get('jobs', []))} candidate roles")

        candidates = disc_res.data.get("jobs", [])
        duplicates_skipped = int(disc_res.data.get("duplicates_skipped", 0))
        saved_jobs: List[Job] = []
        newly_saved_count = 0
        counts = {"Verified": 0, "Listed": 0, "Unverified": 0, "Expired": 0, "suspicious": 0}

        for item in candidates:
            existing = self.db.query(Job).filter(Job.dedup_hash == item["dedup_hash"]).first()
            ver_res = self.verification_agent.run_with_retry(job_payload=item, check_live_url=check_live_urls)
            vdata = ver_res.data
            vstatus = vdata.get("verification_status", "Unverified")
            is_suspicious = bool(vdata.get("is_suspicious", False))
            counts[vstatus] = counts.get(vstatus, 0) + 1
            if is_suspicious:
                counts["suspicious"] += 1

            if existing:
                existing.verification_status = vstatus
                existing.verification_notes = vdata.get("verification_notes", [])
                existing.is_suspicious = is_suspicious
                existing.last_verified_at = vdata.get("verified_at")
                job = existing
                duplicates_skipped += 1
            else:
                job = Job(
                    dedup_hash=item["dedup_hash"],
                    title=item["title"],
                    role_category=item["role_category"],
                    company_name=item["company_name"],
                    company_domain=item["company_domain"],
                    location=item["location"],
                    is_remote_india=item["is_remote_india"],
                    employment_type=item["employment_type"],
                    internship_duration=item["internship_duration"],
                    stipend_text=item["stipend_text"],
                    eligibility_criteria=item["eligibility_criteria"],
                    eligible_grad_years=item["eligible_grad_years"],
                    required_skills=item["required_skills"],
                    description_text=item["description_text"],
                    application_deadline=item["application_deadline"],
                    application_url=item["application_url"],
                    source_url=item["source_url"],
                    source_platform=item["source_platform"],
                    verification_status=vstatus,
                    verification_notes=vdata.get("verification_notes", []),
                    is_suspicious=is_suspicious,
                    discovered_at=item["discovered_at"],
                    last_verified_at=vdata.get("verified_at"),
                    embedding_vector=item["embedding_vector"],
                )
                self.db.add(job)
                self.db.flush()
                newly_saved_count += 1

            audit = JobVerification(
                job_id=job.id,
                status=vstatus,
                http_status=vdata.get("http_status"),
                checks_passed=vdata.get("checks_passed", []),
                fraud_flags=vdata.get("fraud_flags", []),
                checked_url=vdata.get("checked_url", job.application_url),
                verified_at=vdata.get("verified_at"),
            )
            self.db.add(audit)
            saved_jobs.append(job)

        self.db.commit()
        for j in saved_jobs:
            self.db.refresh(j)

        ver_summary_result = AgentResult(
            agent_name=self.verification_agent.agent_name,
            status="success",
            data={"counts": counts},
            source_references=[j.source_url for j in saved_jobs[:10]],
            duration_ms=0,
        )
        self._record_run(
            ver_summary_result,
            f"Verified {len(saved_jobs)} jobs (Verified={counts['Verified']}, Listed={counts['Listed']}, Unverified={counts['Unverified']}, Expired={counts['Expired']}, Suspicious={counts['suspicious']})",
        )

        return {
            "discovered_count": len(candidates),
            "newly_saved_count": newly_saved_count,
            "duplicates_skipped": duplicates_skipped,
            "verified_count": counts["Verified"],
            "listed_count": counts["Listed"],
            "unverified_count": counts["Unverified"],
            "expired_count": counts["Expired"],
            "suspicious_flagged_count": counts["suspicious"],
            "source_references": disc_res.source_references,
            "jobs": saved_jobs,
        }

    def verify_existing_job(self, job_id: str, check_live_url: bool = True) -> Job:
        job = self.db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise KeyError(f"Job {job_id} not found")
        ver_res = self.verification_agent.run_with_retry(
            job_payload={
                "title": job.title,
                "company_name": job.company_name,
                "description_text": job.description_text,
                "application_url": job.application_url,
                "source_url": job.source_url,
                "source_platform": job.source_platform,
                "application_deadline": job.application_deadline,
            },
            check_live_url=check_live_url,
        )
        vdata = ver_res.data
        job.verification_status = vdata["verification_status"]
        job.verification_notes = vdata["verification_notes"]
        job.is_suspicious = vdata["is_suspicious"]
        job.last_verified_at = vdata["verified_at"]

        self.db.add(
            JobVerification(
                job_id=job.id,
                status=vdata["verification_status"],
                http_status=vdata.get("http_status"),
                checks_passed=vdata.get("checks_passed", []),
                fraud_flags=vdata.get("fraud_flags", []),
                checked_url=vdata["checked_url"],
                verified_at=vdata["verified_at"],
            )
        )
        self.db.commit()
        self.db.refresh(job)
        self._record_run(ver_res, f"Verified job {job.company_name} — {job.title}: {job.verification_status}")
        return job

    # ── Phase 3: AI Job Matching ──────────────────────────────────────────────
    def compute_matches(
        self,
        resume_id: Optional[str] = None,
        custom_weights: Optional[Dict[str, float]] = None,
        include_unverified: bool = False,
    ) -> List[JobMatch]:
        resume = self._get_active_resume(resume_id)
        q = self.db.query(Job).filter(Job.is_suspicious.is_(False))
        if not include_unverified:
            q = q.filter(Job.verification_status.in_(["Verified", "Listed"]))
        jobs = q.all()

        job_dicts = [
            {
                "id": j.id,
                "title": j.title,
                "role_category": j.role_category,
                "company_name": j.company_name,
                "location": j.location,
                "is_remote_india": j.is_remote_india,
                "eligible_grad_years": j.eligible_grad_years or [],
                "required_skills": j.required_skills or [],
                "verification_status": j.verification_status,
                "is_suspicious": j.is_suspicious,
                "source_url": j.source_url,
                "embedding_vector": j.embedding_vector or [],
            }
            for j in jobs
        ]

        res = self.matching_agent.run_with_retry(
            profile=resume.structured_profile,
            resume_vector=resume.embedding_vector or [],
            jobs=job_dicts,
            custom_weights=custom_weights,
        )

        # Replace prior computed matches for this resume cleanly
        self.db.query(JobMatch).filter(JobMatch.resume_id == resume.id).delete()
        saved: List[JobMatch] = []
        for m in res.data.get("matches", []):
            jm = JobMatch(
                resume_id=resume.id,
                job_id=m["job_id"],
                total_score=m["total_score"],
                skill_score=m["skill_score"],
                project_score=m["project_score"],
                role_score=m["role_score"],
                eligibility_score=m["eligibility_score"],
                location_score=m["location_score"],
                weights_used=m["weights_used"],
                match_reasons=m["match_reasons"],
                missing_skills=m["missing_skills"],
                eligibility_concerns=m["eligibility_concerns"],
                recommended_prep=m["recommended_prep"],
                priority=m["priority"],
                disclaimer=m["disclaimer"],
            )
            self.db.add(jm)
            saved.append(jm)
        self.db.commit()
        for s in saved:
            self.db.refresh(s)
        self._record_run(res, f"Scored {len(saved)} jobs against resume {resume.filename}")
        return saved

    # ── Phase 4: Startups & Referral Network ──────────────────────────────────
    def discover_startups(
        self,
        cities: Optional[List[str]] = None,
        sectors: Optional[List[str]] = None,
        resume_id: Optional[str] = None,
        include_live_web: bool = False,
        max_search_results: int = 12,
    ) -> List[Dict[str, Any]]:
        student_skills: List[str] = []
        try:
            resume = self._get_active_resume(resume_id)
            p = resume.structured_profile
            student_skills = (
                (p.get("programming_languages") or [])
                + (p.get("frameworks_and_tools") or [])
                + (p.get("domains_and_concepts") or [])
            )
        except KeyError:
            pass

        res = self.startup_agent.run_with_retry(
            cities=cities,
            sectors=sectors,
            student_skills=student_skills,
            include_live_web=include_live_web,
            max_search_results=max_search_results,
        )
        self._last_detected_gh_boards = res.data.get("detected_greenhouse_boards", [])
        self._last_detected_lv_boards = res.data.get("detected_lever_boards", [])
        self._last_detected_ab_boards = res.data.get("detected_ashby_boards", [])
        items = res.data.get("startups", [])
        enriched: List[Dict[str, Any]] = []

        for st in items:
            row = self.db.query(Startup).filter(Startup.name == st["name"]).first()
            if not row:
                row = Startup(
                    name=st["name"],
                    website=st["website"],
                    city=st["city"],
                    sector=st["sector"],
                    product_description=st["product_description"],
                    founders=st["founders"],
                    engineering_leadership=st["engineering_leadership"],
                    tech_stack=st["tech_stack"],
                    careers_url=st["careers_url"],
                    public_recruiting_contact=st["public_recruiting_contact"],
                    source_url=st["source_url"],
                    last_verified_at=st["last_verified_at"],
                )
                self.db.add(row)
                self.db.flush()
            else:
                if st.get("careers_url"):
                    row.careers_url = st["careers_url"]
                if st.get("public_recruiting_contact"):
                    row.public_recruiting_contact = st["public_recruiting_contact"]
                if st.get("tech_stack"):
                    row.tech_stack = st["tech_stack"]
                row.last_verified_at = st["last_verified_at"]
            jobs_count = self.db.query(Job).filter(Job.company_name.ilike(f"%{row.name}%")).count()
            enriched.append(
                {
                    "id": row.id,
                    "name": row.name,
                    "website": row.website,
                    "city": row.city,
                    "sector": row.sector,
                    "product_description": row.product_description,
                    "founders": row.founders,
                    "engineering_leadership": row.engineering_leadership,
                    "tech_stack": row.tech_stack,
                    "careers_url": row.careers_url,
                    "public_recruiting_contact": row.public_recruiting_contact,
                    "source_url": row.source_url,
                    "skill_overlap_score": st["skill_overlap_score"],
                    "matching_skills": st["matching_skills"],
                    "open_jobs_count": jobs_count,
                }
            )
        self.db.commit()
        self._record_run(res, f"Discovered {len(enriched)} startups across target hubs")
        return enriched

    def _upsert_connections_and_match(self, parsed: List[Dict[str, Any]], student_id: str) -> List[ReferralMatch]:
        existing_map = {
            (c.full_name, c.company): c
            for c in self.db.query(LinkedInConnection).filter(LinkedInConnection.student_id == student_id).all()
        }
        conns: List[LinkedInConnection] = []
        for item in parsed:
            key = (item["full_name"], item["company"])
            existing = existing_map.get(key)
            if not existing:
                existing = LinkedInConnection(student_id=student_id, **item)
                self.db.add(existing)
                existing_map[key] = existing
            conns.append(existing)
        self.db.flush()

        jobs = self.db.query(Job).all()
        startups = self.db.query(Startup).all()
        res = self.referral_agent.run_with_retry(
            connections=[
                {
                    "id": c.id,
                    "full_name": c.full_name,
                    "company": c.company,
                    "position": c.position,
                    "relationship_context": c.relationship_context,
                }
                for c in conns
            ],
            target_jobs=[{"id": j.id, "title": j.title, "company_name": j.company_name} for j in jobs],
            target_startups=[{"id": s.id, "name": s.name} for s in startups],
        )

        self.db.query(ReferralMatch).filter(ReferralMatch.student_id == student_id).delete()
        saved: List[ReferralMatch] = []
        for rm in res.data.get("referral_matches", []):
            row = ReferralMatch(
                student_id=student_id,
                connection_id=rm["connection_id"],
                job_id=rm["job_id"],
                company_name=rm["company_name"],
                relevance_score=rm["relevance_score"],
                score_breakdown=rm["score_breakdown"],
                rationale=rm["rationale"],
            )
            self.db.add(row)
            saved.append(row)
        self.db.commit()
        self._record_run(res, f"Imported {len(conns)} LinkedIn connections and ranked {len(saved)} referral paths")
        return (
            self.db.query(ReferralMatch)
            .filter(ReferralMatch.student_id == student_id)
            .order_by(ReferralMatch.relevance_score.desc())
            .all()
        )

    def import_and_match_referrals(self, csv_bytes: bytes, student_id: Optional[str] = None) -> List[ReferralMatch]:
        if not student_id:
            resume = self._get_active_resume()
            student_id = resume.student_id
        parsed = parse_linkedin_connections_csv(csv_bytes)
        return self._upsert_connections_and_match(parsed, student_id)

    def import_linkedin_export_bundle(self, source: Path | bytes, student_id: Optional[str] = None) -> Dict[str, Any]:
        bundle = parse_linkedin_export_bundle(source)
        resume = self.ingest_resume(
            raw_text=bundle["resume_text"],
            filename=bundle["filename"],
            file_type="txt",
            student_name=bundle["full_name"],
            college=bundle["college"],
            graduation_year=bundle["graduation_year"],
            preferred_locations=bundle["preferred_locations"],
            student_id=student_id,
        )
        # Ensure preferred_roles includes LinkedIn Job Seeker Preferences
        student = self.db.query(Student).filter(Student.id == resume.student_id).first()
        if student:
            student.preferred_roles = bundle["preferred_roles"]
            self.db.commit()

        ref_matches = self._upsert_connections_and_match(bundle["connections"], resume.student_id)

        existing_apps = {
            (a.company_name.lower(), a.role_title.lower())
            for a in self.db.query(Application).filter(Application.student_id == resume.student_id).all()
        }
        apps_added = 0
        for item in bundle["applications"]:
            key = (item["company_name"].lower(), item["role_title"].lower())
            if key in existing_apps:
                continue
            existing_apps.add(key)
            self.db.add(
                Application(
                    student_id=resume.student_id,
                    company_name=item["company_name"],
                    role_title=item["role_title"],
                    status=item["status"],
                    applied_date=item["applied_date"],
                    notes=item["notes"],
                )
            )
            apps_added += 1
        self.db.commit()

        computed_matches = self.compute_matches(resume_id=resume.id) if self.db.query(Job).count() > 0 else []
        return {
            "resume_id": resume.id,
            "student_id": resume.student_id,
            "full_name": bundle["full_name"],
            "graduation_year": bundle["graduation_year"],
            "connections_imported": len(bundle["connections"]),
            "followed_companies_count": len(bundle["followed_companies"]),
            "followed_companies_sample": bundle["followed_companies"][:20],
            "applications_imported": apps_added,
            "referral_matches_count": len(ref_matches),
            "matches_computed": len(computed_matches),
        }

    # ── Phase 5: Outreach Copilot & Tracker ───────────────────────────────────
    def create_outreach_draft(
        self,
        channel: str,
        resume_id: Optional[str] = None,
        job_id: Optional[str] = None,
        startup_id: Optional[str] = None,
        connection_id: Optional[str] = None,
        recipient_name: str = "",
        recipient_role: str = "",
        recipient_company: str = "",
        relationship_note: Optional[str] = None,
    ) -> OutreachDraft:
        resume = self._get_active_resume(resume_id)
        job = self.db.query(Job).filter(Job.id == job_id).first() if job_id else None
        startup = self.db.query(Startup).filter(Startup.id == startup_id).first() if startup_id else None
        conn = self.db.query(LinkedInConnection).filter(LinkedInConnection.id == connection_id).first() if connection_id else None

        rec_name = recipient_name or (conn.full_name if conn else (startup.founders[0] if startup and startup.founders else ""))
        rec_role = recipient_role or (conn.position if conn else "")
        rec_comp = recipient_company or (job.company_name if job else (startup.name if startup else (conn.company if conn else "")))

        res = self.outreach_agent.run_with_retry(
            channel=channel,
            profile=resume.structured_profile,
            recipient_name=rec_name,
            recipient_role=rec_role,
            recipient_company=rec_comp,
            job_title=job.title if job else None,
            job_url=job.application_url if job else (startup.careers_url if startup else None),
            relationship_note=relationship_note or (conn.relationship_context if conn else None),
        )
        d = res.data
        draft = OutreachDraft(
            student_id=resume.student_id,
            job_id=job_id,
            startup_id=startup_id,
            connection_id=connection_id,
            channel=d["channel"],
            recipient_name=d["recipient_name"],
            recipient_role=d["recipient_role"],
            recipient_company=d["recipient_company"],
            subject=d["subject"],
            body=d["body"],
            approval_status="pending_review",
        )
        self.db.add(draft)
        self.db.commit()
        self.db.refresh(draft)
        self._record_run(res, f"Generated {channel} draft for {rec_comp} (awaiting explicit student approval)")
        return draft

    # ── 12-Step Full Automation Workflow ──────────────────────────────────────
    def run_full_automation_workflow(
        self,
        resume_id: Optional[str] = None,
        cities: Optional[List[str]] = None,
        include_live_web: bool = False,
        generate_top_drafts: int = 3,
    ) -> Dict[str, Any]:
        resume = self._get_active_resume(resume_id)
        target_cities = cities or resume.structured_profile.get("preferred_locations") or [
            "Bengaluru",
            "Hyderabad",
            "Pune",
            "Remote India",
        ]
        startups = self.discover_startups(
            cities=target_cities,
            resume_id=resume.id,
            include_live_web=include_live_web,
        )
        career_pages = [
            {"company_name": s["name"], "careers_url": s["careers_url"], "city": s["city"]}
            for s in startups
            if s.get("careers_url")
        ]
        disc_summary = self.discover_and_verify_jobs(
            cities=target_cities,
            greenhouse_boards=getattr(self, "_last_detected_gh_boards", []),
            lever_boards=getattr(self, "_last_detected_lv_boards", []),
            ashby_boards=getattr(self, "_last_detected_ab_boards", []),
            career_pages=career_pages[:15] if include_live_web else [],
            include_live_web=include_live_web,
            include_curated_seeds=True,
        )
        matches = self.compute_matches(resume_id=resume.id)

        drafts_created: List[OutreachDraft] = []
        for jm in matches[:generate_top_drafts]:
            job = self.db.query(Job).filter(Job.id == jm.job_id).first()
            if not job:
                continue
            draft = self.create_outreach_draft(
                channel="recruiter_email",
                resume_id=resume.id,
                job_id=job.id,
                recipient_name="Hiring Team",
                recipient_company=job.company_name,
            )
            drafts_created.append(draft)

        return {
            "resume_id": resume.id,
            "student_name": resume.structured_profile.get("full_name"),
            "jobs_discovered": disc_summary["discovered_count"],
            "verified_jobs": disc_summary["verified_count"],
            "startups_indexed": len(startups),
            "matches_computed": len(matches),
            "top_match_score": matches[0].total_score if matches else 0.0,
            "drafts_pending_approval": len(drafts_created),
        }
