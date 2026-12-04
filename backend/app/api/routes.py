"""FastAPI versioned REST API endpoints covering Phases 1 through 6."""
from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, text
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.agents.application_tracker import (
    ApplicationTrackingAgent,
    days_until_follow_up,
    default_follow_up_date,
    is_follow_up_due,
)
from app.agents.orchestrator import CentralOrchestrator
from app.agents.referral_matching import (
    build_linkedin_people_search_links,
    build_linkedin_person_search_url,
    extract_job_context_from_url,
    normalize_company_key,
    normalize_linkedin_profile_url,
    score_referral_willingness,
)
from app.agents.resume_tailor import ResumeTailorAgent, build_tailored_ats_docx_bytes, build_tailored_ats_pdf_bytes
from app.agents.verification import VerificationAgent
from app.core.config import DATA_DIR, settings
from app.core.database import get_db
from app.core.llm import get_embedding_provider, get_llm_provider
from app.models.entities import (
    AgentRun,
    Application,
    CommunityPost,
    Job,
    JobMatch,
    LinkedInConnection,
    OutreachDraft,
    ReferralMatch,
    Resume,
    Startup,
    Student,
)
from app.schemas.contracts import (
    ApplicationCreateRequest,
    ApplicationRead,
    ApplicationUpdateRequest,
    AutomationWorkflowRequest,
    CommunityPostCreate,
    CommunityPostRead,
    ComputeMatchesRequest,
    EmailSyncRequest,
    JobDiscoverRequest,
    JobDiscoverResponse,
    JobMatchRead,
    JobRead,
    JobVerifyPayloadRequest,
    LinkedInConnectionRead,
    OutreachDraftRead,
    OutreachDraftUpdateRequest,
    OutreachGenerateRequest,
    ReferralLinkSearchRequest,
    ReferralMatchRead,
    ResumeResponse,
    StartupDiscoverRequest,
    StartupRead,
    StudentPrivacyUpdate,
    StructuredResumeProfile,
    TailorResumeExportRequest,
    TailorResumeRequest,
)
from app.services.demo_profiles import build_bandari_shaurya_pdf_bytes, ensure_sample_resumes_on_disk
from app.services.email_status_sync import classify_application_email, fetch_recent_imap_emails
from app.services.linkedin_export_loader import DEFAULT_RAHUL_EXPORT_PATH
from app.services.resume_extractors import extract_text_from_bytes

router = APIRouter()


def _to_resume_response(r: Resume) -> ResumeResponse:
    return ResumeResponse(
        id=r.id,
        student_id=r.student_id,
        filename=r.filename,
        file_type=r.file_type,
        structured_profile=StructuredResumeProfile(**r.structured_profile),
        embedding_dimension=len(r.embedding_vector or []),
        embedding_provider=r.embedding_provider,
        parser_warnings=r.parser_warnings or [],
        created_at=r.created_at,
    )


def _to_job_read(j: Job) -> JobRead:
    return JobRead(
        id=j.id,
        title=j.title,
        role_category=j.role_category,
        company_name=j.company_name,
        company_domain=j.company_domain,
        location=j.location,
        is_remote_india=j.is_remote_india,
        employment_type=j.employment_type,
        internship_duration=j.internship_duration,
        stipend_text=j.stipend_text,
        eligibility_criteria=j.eligibility_criteria,
        eligible_grad_years=j.eligible_grad_years or [],
        required_skills=j.required_skills or [],
        description_text=j.description_text or "",
        application_deadline=j.application_deadline,
        application_url=j.application_url,
        source_url=j.source_url,
        source_platform=j.source_platform,
        verification_status=j.verification_status,
        verification_notes=j.verification_notes or [],
        is_suspicious=j.is_suspicious,
        discovered_at=j.discovered_at,
        last_verified_at=j.last_verified_at,
    )


def _detect_platform_from_url(url: Optional[str]) -> str:
    low = (url or "").lower()
    for token, label in (
        ("linkedin.com", "LinkedIn"),
        ("instahyre.com", "Instahyre"),
        ("internshala.com", "Internshala"),
        ("naukri.com", "Naukri"),
        ("greenhouse.io", "Greenhouse"),
        ("lever.co", "Lever"),
        ("ashbyhq.com", "Ashby"),
        ("smartrecruiters.com", "SmartRecruiters"),
        ("myworkdayjobs.com", "Workday"),
        ("unstop.com", "Unstop"),
        ("wellfound.com", "Wellfound"),
        ("remotive.com", "Remotive"),
    ):
        if token in low:
            return label
    return "Company Careers" if low.startswith("http") else "CampusHire AI"


def _to_application_read(a: Application) -> ApplicationRead:
    return ApplicationRead(
        id=a.id,
        student_id=a.student_id,
        job_id=a.job_id,
        company_name=a.company_name,
        role_title=a.role_title,
        source_platform=a.source_platform or "CampusHire AI",
        application_url=a.application_url,
        status=a.status.title() if a.status else "Saved",
        process_stage=(a.process_stage or a.status or "Saved").title(),
        applied_date=a.applied_date,
        recruiter_contact=a.recruiter_contact,
        referral_status=a.referral_status,
        interview_date=a.interview_date,
        follow_up_date=a.follow_up_date,
        follow_up_due=is_follow_up_due(a.follow_up_date, a.status),
        days_until_follow_up=days_until_follow_up(a.follow_up_date, a.status),
        next_action=a.next_action,
        history=a.history or [],
        notes=a.notes,
        created_at=a.created_at,
        updated_at=a.updated_at,
    )


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    provider = get_embedding_provider()
    llm = get_llm_provider()
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "llm_provider": llm.name if llm else "local_deterministic",
        "embedding_provider": provider.name,
        "implemented_phases": [1, 2, 3, 4, 5, 6],
        "counts": {
            "resumes": db.query(Resume).count(),
            "jobs": db.query(Job).count(),
            "matches": db.query(JobMatch).count(),
            "applications": db.query(Application).count(),
        },
    }


@router.get("/agents/runs")
def list_agent_runs(limit: int = Query(25, ge=1, le=100), db: Session = Depends(get_db)):
    runs = db.query(AgentRun).order_by(AgentRun.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "agent_name": r.agent_name,
            "status": r.status,
            "summary": r.summary,
            "source_references": r.source_references,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at,
        }
        for r in runs
    ]


# ── Phase 1: Resume Intelligence Engine ───────────────────────────────────────
@router.post("/resumes/upload", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    student_name: Optional[str] = Form(default=None),
    college: Optional[str] = Form(default=None),
    graduation_year: Optional[int] = Form(default=None),
    preferred_locations: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        raw_text, ext = extract_text_from_bytes(content, file.filename or "resume.txt")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    loc_list = [x.strip() for x in preferred_locations.split(",") if x.strip()] if preferred_locations else None
    orchestrator = CentralOrchestrator(db)
    resume = orchestrator.ingest_resume(
        raw_text=raw_text,
        filename=file.filename or "resume",
        file_type=ext,
        student_name=student_name,
        college=college,
        graduation_year=graduation_year,
        preferred_locations=loc_list,
    )
    if db.query(Job).filter(Job.is_suspicious.is_(False)).count() > 0:
        orchestrator.compute_matches(resume_id=resume.id)
    return _to_resume_response(resume)


@router.post("/resumes/seed-demo", response_model=ResumeResponse, status_code=status.HTTP_201_CREATED)
def seed_bandari_shaurya_demo(db: Session = Depends(get_db)):
    ensure_sample_resumes_on_disk()
    pdf_bytes = build_bandari_shaurya_pdf_bytes()
    raw_text, ext = extract_text_from_bytes(pdf_bytes, "bandari_shaurya_resume.pdf")
    orchestrator = CentralOrchestrator(db)
    resume = orchestrator.ingest_resume(
        raw_text=raw_text,
        filename="bandari_shaurya_resume.pdf",
        file_type=ext,
    )
    return _to_resume_response(resume)


@router.get("/resumes", response_model=List[ResumeResponse])
def list_resumes(db: Session = Depends(get_db)):
    rows = db.query(Resume).order_by(Resume.created_at.desc()).all()
    return [_to_resume_response(r) for r in rows]


@router.get("/resumes/{resume_id}", response_model=ResumeResponse)
def get_resume(resume_id: str, db: Session = Depends(get_db)):
    row = db.query(Resume).filter(Resume.id == resume_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Resume not found")
    return _to_resume_response(row)


@router.post("/resumes/tailor")
def tailor_resume_for_job(req: TailorResumeRequest, db: Session = Depends(get_db)):
    resume = (
        db.query(Resume).filter(Resume.id == req.resume_id).first()
        if req.resume_id
        else db.query(Resume).order_by(Resume.created_at.desc()).first()
    )
    if not resume:
        raise HTTPException(status_code=404, detail="Upload or load a resume first.")

    job = db.query(Job).filter(Job.id == req.job_id).first() if req.job_id else None
    job_title = (req.job_title or (job.title if job else "")).strip() or "Software / AI Engineer Intern"
    company_name = (req.company_name or (job.company_name if job else "")).strip() or "Target Company"
    jd_text = (req.job_description or (job.description_text if job else "")).strip()
    if not jd_text:
        raise HTTPException(status_code=400, detail="Select a tracked job or paste a job description to tailor against.")

    agent = ResumeTailorAgent()
    res = agent.run_with_retry(
        profile=resume.structured_profile,
        raw_text=resume.raw_text,
        job_title=job_title,
        company_name=company_name,
        job_description=jd_text,
        required_skills=job.required_skills if job else None,
    )
    db.add(
        AgentRun(
            agent_name=res.agent_name,
            status=res.status,
            summary=f"Tailored ATS resume for {company_name} — {job_title} (ATS {res.data['ats_score']}%)",
            logs=res.logs,
            source_references=res.source_references,
            duration_ms=res.duration_ms,
        )
    )
    db.commit()
    return res.data


@router.post("/resumes/tailor/export")
def export_tailored_ats_resume(req: TailorResumeExportRequest):
    name_slug = re.sub(r"[^a-z0-9]+", "_", (req.tailored_resume.get("full_name") or "ats_resume").lower()).strip("_") or "ats_resume"
    if req.format == "pdf":
        data = build_tailored_ats_pdf_bytes(req.tailored_resume)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{name_slug}_ats_tailored.pdf"'},
        )
    data = build_tailored_ats_docx_bytes(req.tailored_resume)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{name_slug}_ats_tailored.docx"'},
    )


# ── Phase 2: Autonomous Job Discovery & Verification ──────────────────────────
@router.post("/jobs/discover", response_model=JobDiscoverResponse)
def discover_jobs(req: JobDiscoverRequest, db: Session = Depends(get_db)):
    orchestrator = CentralOrchestrator(db)
    result = orchestrator.discover_and_verify_jobs(
        cities=req.cities,
        roles=req.roles,
        greenhouse_boards=req.greenhouse_boards,
        lever_boards=req.lever_boards,
        include_live_web=req.include_live_web,
        include_curated_seeds=req.include_curated_seeds,
        max_per_source=req.max_per_source,
        check_live_urls=req.check_live_urls,
    )
    return JobDiscoverResponse(
        discovered_count=result["discovered_count"],
        newly_saved_count=result["newly_saved_count"],
        duplicates_skipped=result["duplicates_skipped"],
        verified_count=result["verified_count"],
        listed_count=result["listed_count"],
        unverified_count=result["unverified_count"],
        expired_count=result["expired_count"],
        suspicious_flagged_count=result["suspicious_flagged_count"],
        source_references=result["source_references"],
        jobs=[_to_job_read(j) for j in result["jobs"]],
    )


@router.post("/jobs/verify/{job_id}", response_model=JobRead)
def verify_job(job_id: str, check_live_url: bool = True, db: Session = Depends(get_db)):
    orchestrator = CentralOrchestrator(db)
    try:
        job = orchestrator.verify_existing_job(job_id, check_live_url=check_live_url)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _to_job_read(job)


@router.post("/jobs/verify-payload")
def verify_job_payload(req: JobVerifyPayloadRequest):
    agent = VerificationAgent()
    res = agent.run_with_retry(job_payload=req.model_dump(), check_live_url=req.check_live_url)
    return res.data


@router.get("/jobs", response_model=List[JobRead])
def list_jobs(
    city: Optional[str] = None,
    role_category: Optional[str] = None,
    verification_status: Optional[str] = None,
    employment_type: Optional[str] = None,
    hide_suspicious: bool = False,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Job)
    if city:
        if city.lower() == "remote india":
            q = q.filter(or_(Job.location.ilike("%remote%"), Job.is_remote_india.is_(True)))
        else:
            q = q.filter(Job.location.ilike(f"%{city}%"))
    if role_category:
        q = q.filter(Job.role_category == role_category)
    if verification_status:
        q = q.filter(Job.verification_status == verification_status)
    if employment_type:
        q = q.filter(Job.employment_type == employment_type)
    if hide_suspicious:
        q = q.filter(Job.is_suspicious.is_(False))
    if search:
        like = f"%{search}%"
        q = q.filter(or_(Job.title.ilike(like), Job.company_name.ilike(like), Job.description_text.ilike(like)))
    rows = q.order_by(Job.discovered_at.desc()).all()
    return [_to_job_read(j) for j in rows]


@router.get("/jobs/{job_id}")
def get_job_detail(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job": _to_job_read(job),
        "verification_history": [
            {
                "id": v.id,
                "status": v.status,
                "http_status": v.http_status,
                "checks_passed": v.checks_passed,
                "fraud_flags": v.fraud_flags,
                "checked_url": v.checked_url,
                "verified_at": v.verified_at,
            }
            for v in job.verifications
        ],
    }


# ── Phase 3: AI Job Matching Engine ───────────────────────────────────────────
@router.post("/matches/compute", response_model=List[JobMatchRead])
def compute_matches(req: ComputeMatchesRequest, db: Session = Depends(get_db)):
    orchestrator = CentralOrchestrator(db)
    try:
        matches = orchestrator.compute_matches(
            resume_id=req.resume_id,
            custom_weights=req.weights.model_dump() if req.weights else None,
            include_unverified=req.include_unverified,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    jobs_by_id = {j.id: _to_job_read(j) for j in db.query(Job).all()}
    return [
        JobMatchRead(
            id=m.id,
            resume_id=m.resume_id,
            job_id=m.job_id,
            total_score=m.total_score,
            skill_score=m.skill_score,
            project_score=m.project_score,
            role_score=m.role_score,
            eligibility_score=m.eligibility_score,
            location_score=m.location_score,
            weights_used=m.weights_used,
            match_reasons=m.match_reasons,
            missing_skills=m.missing_skills,
            eligibility_concerns=m.eligibility_concerns,
            recommended_prep=m.recommended_prep,
            priority=m.priority,
            disclaimer=m.disclaimer,
            job=jobs_by_id.get(m.job_id),
        )
        for m in matches
    ]


@router.get("/matches", response_model=List[JobMatchRead])
def list_matches(resume_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(JobMatch)
    if resume_id:
        q = q.filter(JobMatch.resume_id == resume_id)
    matches = q.order_by(JobMatch.total_score.desc()).all()
    jobs_by_id = {j.id: _to_job_read(j) for j in db.query(Job).all()}
    return [
        JobMatchRead(
            id=m.id,
            resume_id=m.resume_id,
            job_id=m.job_id,
            total_score=m.total_score,
            skill_score=m.skill_score,
            project_score=m.project_score,
            role_score=m.role_score,
            eligibility_score=m.eligibility_score,
            location_score=m.location_score,
            weights_used=m.weights_used,
            match_reasons=m.match_reasons,
            missing_skills=m.missing_skills,
            eligibility_concerns=m.eligibility_concerns,
            recommended_prep=m.recommended_prep,
            priority=m.priority,
            disclaimer=m.disclaimer,
            job=jobs_by_id.get(m.job_id),
        )
        for m in matches
    ]


# ── Phase 4: Startup Intelligence & Referral Network ──────────────────────────
@router.post("/startups/discover", response_model=List[StartupRead])
def discover_startups(req: StartupDiscoverRequest, db: Session = Depends(get_db)):
    orchestrator = CentralOrchestrator(db)
    return orchestrator.discover_startups(
        cities=req.cities,
        sectors=req.sectors,
        resume_id=req.resume_id,
        include_live_web=req.include_live_web,
        max_search_results=req.max_search_results,
    )


@router.get("/startups", response_model=List[StartupRead])
def list_startups(city: Optional[str] = None, db: Session = Depends(get_db)):
    from app.models.entities import Startup
    q = db.query(Startup)
    if city and city != "All":
        q = q.filter(Startup.city.ilike(f"%{city}%"))
    rows = q.all()
    if not rows:
        orchestrator = CentralOrchestrator(db)
        cities = [city] if city and city != "All" else None
        return orchestrator.discover_startups(cities=cities)

    latest_resume = db.query(Resume).order_by(Resume.created_at.desc()).first()
    student_set: set[str] = set()
    if latest_resume:
        p = latest_resume.structured_profile
        student_set = {
            s.lower()
            for s in (
                (p.get("programming_languages") or [])
                + (p.get("frameworks_and_tools") or [])
                + (p.get("domains_and_concepts") or [])
            )
        }

    items: List[StartupRead] = []
    for r in rows:
        stack = r.tech_stack or []
        matched = [t for t in stack if t.lower() in student_set] if student_set else []
        overlap = round((len(matched) / max(len(stack), 1)) * 100.0, 1) if student_set else 0.0
        items.append(
            StartupRead(
                id=r.id,
                name=r.name,
                website=r.website,
                city=r.city,
                sector=r.sector,
                product_description=r.product_description,
                founders=r.founders or [],
                engineering_leadership=r.engineering_leadership or [],
                tech_stack=stack,
                careers_url=r.careers_url,
                public_recruiting_contact=r.public_recruiting_contact,
                source_url=r.source_url,
                skill_overlap_score=overlap,
                matching_skills=matched,
                open_jobs_count=db.query(Job).filter(Job.company_name.ilike(f"%{r.name}%")).count(),
            )
        )
    items.sort(key=lambda s: (-s.skill_overlap_score, 0 if s.city in ("Bengaluru", "Hyderabad") else 1, s.name))
    return items


def _to_referral_match_read(m: ReferralMatch, c: LinkedInConnection) -> ReferralMatchRead:
    return ReferralMatchRead(
        id=m.id,
        connection=LinkedInConnectionRead(
            id=c.id,
            full_name=c.full_name,
            company=c.company,
            position=c.position,
            profile_url=normalize_linkedin_profile_url(c.profile_url, c.full_name, c.company),
            search_url=build_linkedin_person_search_url(c.full_name, c.company),
            email=c.email,
            category=c.category,
            relationship_context=c.relationship_context,
        ),
        company_name=m.company_name,
        job_id=m.job_id,
        relevance_score=m.relevance_score,
        score_breakdown=m.score_breakdown,
        rationale=m.rationale,
    )


@router.post("/referrals/import-csv", response_model=List[ReferralMatchRead])
async def import_linkedin_csv(
    file: UploadFile = File(...),
    student_id: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    content = await file.read()
    orchestrator = CentralOrchestrator(db)
    try:
        matches = orchestrator.import_and_match_referrals(content, student_id=student_id)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    conns_by_id = {c.id: c for c in db.query(LinkedInConnection).all()}
    return [
        _to_referral_match_read(m, conns_by_id[m.connection_id])
        for m in matches
        if m.connection_id in conns_by_id
    ]


@router.post("/referrals/seed-demo", response_model=List[ReferralMatchRead])
def seed_demo_referrals(db: Session = Depends(get_db)):
    sample_csv = Path(DATA_DIR / "sample_linkedin_connections.csv").read_bytes()
    orchestrator = CentralOrchestrator(db)
    try:
        matches = orchestrator.import_and_match_referrals(sample_csv)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    conns_by_id = {c.id: c for c in db.query(LinkedInConnection).all()}
    return [
        _to_referral_match_read(m, conns_by_id[m.connection_id])
        for m in matches
        if m.connection_id in conns_by_id
    ]


@router.post("/linkedin/import-local")
def import_local_rahul_linkedin_export(db: Session = Depends(get_db)):
    if not DEFAULT_RAHUL_EXPORT_PATH.exists():
        raise HTTPException(status_code=404, detail=f"LinkedIn export folder not found at {DEFAULT_RAHUL_EXPORT_PATH}")
    orchestrator = CentralOrchestrator(db)
    return orchestrator.import_linkedin_export_bundle(DEFAULT_RAHUL_EXPORT_PATH)


@router.post("/linkedin/import-zip")
async def import_uploaded_linkedin_zip(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Upload a .zip LinkedIn Data Export archive.")
    content = await file.read()
    orchestrator = CentralOrchestrator(db)
    return orchestrator.import_linkedin_export_bundle(content)


@router.get("/referrals/summary")
def referral_network_summary(student_id: Optional[str] = None, db: Session = Depends(get_db)):
    from collections import Counter

    conns_q = db.query(LinkedInConnection)
    if student_id:
        conns_q = conns_q.filter(LinkedInConnection.student_id == student_id)
    conns = conns_q.all()

    jobs = db.query(Job).all()
    job_counts_by_key: Counter[str] = Counter()
    for j in jobs:
        k = normalize_company_key(j.company_name)
        if k:
            job_counts_by_key[k] += 1

    cat_counts = Counter(c.category for c in conns)
    by_comp: dict[str, dict] = {}
    for c in conns:
        comp = (c.company or "").strip()
        if not comp:
            continue
        ck = normalize_company_key(comp)
        if comp not in by_comp:
            by_comp[comp] = {
                "company": comp,
                "company_key": ck,
                "connections": 0,
                "open_jobs_count": job_counts_by_key.get(ck, 0),
                "categories": Counter(),
            }
        by_comp[comp]["connections"] += 1
        by_comp[comp]["categories"][c.category] += 1

    top_companies = sorted(by_comp.values(), key=lambda x: (-x["open_jobs_count"], -x["connections"], x["company"]))[:40]
    return {
        "total_connections": len(conns),
        "category_counts": dict(cat_counts),
        "top_companies": [
            {
                "company": tc["company"],
                "connections": tc["connections"],
                "open_jobs_count": tc["open_jobs_count"],
                "categories": dict(tc["categories"]),
            }
            for tc in top_companies
        ],
    }


@router.get("/referrals", response_model=List[ReferralMatchRead])
def list_referrals(
    student_id: Optional[str] = None,
    category: Optional[str] = None,
    q: Optional[str] = None,
    company: Optional[str] = None,
    only_matched_jobs: bool = False,
    limit: int = Query(150, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    mq = db.query(ReferralMatch)
    if student_id:
        mq = mq.filter(ReferralMatch.student_id == student_id)
    if company:
        mq = mq.filter(ReferralMatch.company_name.ilike(f"%{company}%"))
    if only_matched_jobs:
        mq = mq.filter(ReferralMatch.job_id.isnot(None))
    matches = mq.order_by(ReferralMatch.relevance_score.desc()).all()
    conns_by_id = {c.id: c for c in db.query(LinkedInConnection).all()}

    results: List[ReferralMatchRead] = []
    q_low = q.strip().lower() if q else ""
    for m in matches:
        c = conns_by_id.get(m.connection_id)
        if not c:
            continue
        if category and category != "All" and c.category != category:
            continue
        if q_low and q_low not in f"{c.full_name} {c.company} {c.position} {c.category}".lower():
            continue
        results.append(_to_referral_match_read(m, c))
        if len(results) >= limit:
            break
    return results


@router.post("/referrals/find-by-link")
def find_referrals_by_job_link(req: ReferralLinkSearchRequest, db: Session = Depends(get_db)):
    url_ctx = extract_job_context_from_url(req.job_url)
    li_id = url_ctx.get("linkedin_job_id")
    matched_job: Optional[Job] = None

    if req.job_url.strip():
        matched_job = db.query(Job).filter(Job.application_url == req.job_url.strip()).first()
        if not matched_job and li_id:
            matched_job = db.query(Job).filter(or_(Job.application_url.ilike(f"%{li_id}%"), Job.source_url.ilike(f"%{li_id}%"))).first()

    app_hint: Optional[Application] = None
    if not matched_job and li_id:
        app_hint = db.query(Application).filter(Application.notes.ilike(f"%{li_id}%")).first()

    startup_hint: Optional[Startup] = None
    if url_ctx.get("domain"):
        dom_root = url_ctx["domain"].split(".")[0]
        if len(dom_root) >= 3:
            startup_hint = db.query(Startup).filter(Startup.website.ilike(f"%{dom_root}%")).first()

    resolved_company = (
        (req.company_name or "").strip()
        or (matched_job.company_name if matched_job else None)
        or (app_hint.company_name if app_hint else None)
        or (startup_hint.name if startup_hint else None)
        or url_ctx.get("company")
        or ""
    )
    resolved_role = (
        (req.role_title or "").strip()
        or (matched_job.title if matched_job else None)
        or (app_hint.role_title if app_hint else None)
        or url_ctx.get("role")
        or ""
    )

    if not resolved_company:
        raise HTTPException(
            status_code=400,
            detail="Could not determine company name from the URL. Enter a company name or valid job link (LinkedIn, Greenhouse, Lever, Instahyre, Internshala, or company careers URL).",
        )

    comp_key = normalize_company_key(resolved_company)
    if not startup_hint and comp_key:
        for st in db.query(Startup).all():
            sk = normalize_company_key(st.name)
            if sk == comp_key or (len(comp_key) >= 4 and len(sk) >= 4 and (comp_key in sk or sk in comp_key)):
                startup_hint = st
                break

    conns_q = db.query(LinkedInConnection)
    if not req.include_shared_network and req.student_id:
        conns_q = conns_q.filter(LinkedInConnection.student_id == req.student_id)
    all_conns = conns_q.all()

    scored_people = []
    seen_profiles = set()
    for c in all_conns:
        ck = normalize_company_key(c.company)
        if not ck:
            continue
        is_match = ck == comp_key or (len(comp_key) >= 4 and len(ck) >= 4 and (comp_key in ck or ck in comp_key))
        if not is_match:
            continue
        dedup_k = (c.full_name.lower(), c.company.lower())
        if dedup_k in seen_profiles:
            continue
        seen_profiles.add(dedup_k)

        is_own = bool(req.student_id and c.student_id == req.student_id)
        likelihood, why = score_referral_willingness(c.category, c.position, resolved_role, is_own)
        scored_people.append(
            {
                "connection_id": c.id,
                "full_name": c.full_name,
                "company": c.company,
                "position": c.position,
                "category": c.category,
                "profile_url": normalize_linkedin_profile_url(c.profile_url, c.full_name, c.company),
                "search_url": build_linkedin_person_search_url(c.full_name, c.company),
                # Never expose another student's private imported email
                "email": c.email if is_own else None,
                "is_own_connection": is_own,
                "referral_likelihood": likelihood,
                "why_refer": why,
            }
        )
    scored_people.sort(key=lambda x: (-x["referral_likelihood"], x["full_name"]))

    matching_jobs = []
    for j in db.query(Job).all():
        jk = normalize_company_key(j.company_name)
        if jk == comp_key or (len(comp_key) >= 4 and len(jk) >= 4 and (comp_key in jk or jk in comp_key)):
            matching_jobs.append(_to_job_read(j))

    return {
        "job_url": req.job_url,
        "resolved_company": resolved_company,
        "resolved_role": resolved_role or None,
        "network_candidates": scored_people[:50],
        "total_network_matches": len(scored_people),
        "startup_leadership": {
            "name": startup_hint.name,
            "founders": startup_hint.founders or [],
            "engineering_leadership": startup_hint.engineering_leadership or [],
            "careers_url": startup_hint.careers_url,
            "public_recruiting_contact": startup_hint.public_recruiting_contact,
        }
        if startup_hint
        else None,
        "linkedin_search_links": build_linkedin_people_search_links(resolved_company, resolved_role or None),
        "matching_open_jobs": matching_jobs[:10],
    }


# ── Phase 5: Outreach Copilot & Application Tracker ───────────────────────────
@router.post("/outreach/draft", response_model=OutreachDraftRead, status_code=status.HTTP_201_CREATED)
def generate_outreach_draft(req: OutreachGenerateRequest, db: Session = Depends(get_db)):
    orchestrator = CentralOrchestrator(db)
    try:
        draft = orchestrator.create_outreach_draft(**req.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return OutreachDraftRead.model_validate(draft, from_attributes=True)


@router.get("/outreach", response_model=List[OutreachDraftRead])
def list_outreach_drafts(db: Session = Depends(get_db)):
    rows = db.query(OutreachDraft).order_by(OutreachDraft.created_at.desc()).all()
    return [OutreachDraftRead.model_validate(r, from_attributes=True) for r in rows]


@router.patch("/outreach/{draft_id}", response_model=OutreachDraftRead)
def update_outreach_draft(draft_id: str, req: OutreachDraftUpdateRequest, db: Session = Depends(get_db)):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    for k, v in req.model_dump(exclude_unset=True).items():
        setattr(draft, k, v)
    db.commit()
    db.refresh(draft)
    return OutreachDraftRead.model_validate(draft, from_attributes=True)


@router.post("/outreach/{draft_id}/approve", response_model=OutreachDraftRead)
def approve_outreach_draft(draft_id: str, db: Session = Depends(get_db)):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    draft.approval_status = "approved"
    draft.approved_at = datetime.now(timezone.utc)
    self_commit = db.commit
    self_commit()
    db.refresh(draft)
    return OutreachDraftRead.model_validate(draft, from_attributes=True)


@router.post("/outreach/{draft_id}/reject", response_model=OutreachDraftRead)
def reject_outreach_draft(draft_id: str, db: Session = Depends(get_db)):
    draft = db.query(OutreachDraft).filter(OutreachDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    draft.approval_status = "rejected"
    db.commit()
    db.refresh(draft)
    return OutreachDraftRead.model_validate(draft, from_attributes=True)


def _resolve_active_student_id(db: Session, student_id: Optional[str]) -> str:
    if student_id:
        return student_id
    latest_res = db.query(Resume).order_by(Resume.created_at.desc()).first()
    if latest_res:
        return latest_res.student_id
    s = db.query(Student).first()
    if not s:
        raise HTTPException(status_code=400, detail="Create or load a student profile first")
    return s.id


@router.post("/applications", response_model=ApplicationRead, status_code=status.HTTP_201_CREATED)
def create_application(req: ApplicationCreateRequest, db: Session = Depends(get_db)):
    student_id = _resolve_active_student_id(db, req.student_id)

    job = db.query(Job).filter(Job.id == req.job_id).first() if req.job_id else None
    app_url = (req.application_url or (job.application_url if job else "")).strip() or None
    url_ctx = extract_job_context_from_url(app_url or "")

    comp = (req.company_name or "").strip() or (job.company_name if job else None) or url_ctx.get("company") or ""
    role = (req.role_title or "").strip() or (job.title if job else None) or url_ctx.get("role") or "Engineering Intern"
    if not comp:
        raise HTTPException(status_code=400, detail="Provide company_name or a recognizable job URL.")

    platform = (req.source_platform or "").strip() or (job.source_platform.title() if job and job.source_platform else _detect_platform_from_url(app_url))
    today_iso = date.today().isoformat()
    applied_date = req.applied_date or (today_iso if req.status == "Applied" else None)
    follow_up_date = req.follow_up_date
    if not follow_up_date and req.status in ("Applied", "Interviewing"):
        follow_up_date = default_follow_up_date(applied_date, days=max(1, req.auto_remind_days))

    stage = (req.process_stage or "").strip() or req.status
    next_action = req.next_action or (
        f"Follow up on {platform} application ({follow_up_date})" if follow_up_date else f"Prepare and submit via {platform}"
    )

    # Deduplicate cleanly when updating/re-applying for the same job or company+role for this student
    existing = None
    if req.job_id:
        existing = db.query(Application).filter(Application.student_id == student_id, Application.job_id == req.job_id).first()
    if not existing:
        existing = (
            db.query(Application)
            .filter(
                Application.student_id == student_id,
                Application.company_name.ilike(comp),
                Application.role_title.ilike(role),
            )
            .first()
        )

    event = {"date": today_iso, "stage": stage, "platform": platform, "note": f"{req.status} via {platform}"}
    if existing:
        existing.status = req.status
        existing.process_stage = stage
        existing.source_platform = platform
        if app_url:
            existing.application_url = app_url
        if applied_date:
            existing.applied_date = applied_date
        if follow_up_date:
            existing.follow_up_date = follow_up_date
        existing.next_action = next_action
        existing.history = list(existing.history or []) + [event]
        if req.notes:
            existing.notes = req.notes
        db.commit()
        db.refresh(existing)
        return _to_application_read(existing)

    app_row = Application(
        student_id=student_id,
        job_id=req.job_id,
        company_name=comp,
        role_title=role,
        source_platform=platform,
        application_url=app_url,
        status=req.status,
        process_stage=stage,
        applied_date=applied_date,
        recruiter_contact=req.recruiter_contact,
        referral_status=req.referral_status,
        interview_date=req.interview_date,
        follow_up_date=follow_up_date,
        next_action=next_action,
        history=[event],
        notes=req.notes,
    )
    db.add(app_row)
    db.commit()
    db.refresh(app_row)
    return _to_application_read(app_row)


@router.get("/applications", response_model=List[ApplicationRead])
def list_applications(student_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Application)
    if student_id:
        q = q.filter(Application.student_id == student_id)
    rows = q.order_by(Application.updated_at.desc()).all()
    items = [_to_application_read(a) for a in rows]
    # Surface due reminders and recently active applications first
    items.sort(key=lambda a: (0 if a.follow_up_due else 1, -(a.updated_at.timestamp() if a.updated_at else 0)))
    return items


@router.get("/applications/summary")
def application_summary(student_id: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Application)
    if student_id:
        q = q.filter(Application.student_id == student_id)
    rows = q.all()
    agent = ApplicationTrackingAgent()
    res = agent.run_with_retry(
        applications=[
            {
                "id": a.id,
                "company_name": a.company_name,
                "role_title": a.role_title,
                "status": a.status,
                "follow_up_date": a.follow_up_date,
            }
            for a in rows
        ]
    )
    return res.data


@router.patch("/applications/{app_id}", response_model=ApplicationRead)
def update_application(app_id: str, req: ApplicationUpdateRequest, db: Session = Depends(get_db)):
    row = db.query(Application).filter(Application.id == app_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Application not found")
    updates = req.model_dump(exclude_unset=True)
    today_iso = date.today().isoformat()
    for k, v in updates.items():
        setattr(row, k, v)
    if updates.get("status") == "Applied" and not row.applied_date:
        row.applied_date = today_iso
    if updates.get("status") in ("Applied", "Interviewing") and not row.follow_up_date:
        row.follow_up_date = default_follow_up_date(row.applied_date, days=5)
    if "status" in updates or "process_stage" in updates:
        if "process_stage" not in updates and "status" in updates:
            row.process_stage = updates["status"]
        row.history = list(row.history or []) + [
            {
                "date": today_iso,
                "stage": row.process_stage or row.status,
                "platform": row.source_platform or "CampusHire AI",
                "note": f"Moved to {row.process_stage or row.status}",
            }
        ]
    db.commit()
    db.refresh(row)
    return _to_application_read(row)


STAGE_ORDER = {
    "Saved": 0,
    "Applied": 1,
    "Online Assessment": 2,
    "Technical Interview": 3,
    "Interviewing": 3,
    "HR / Final Round": 4,
    "Offer": 5,
    "Rejected": 5,
}


@router.get("/applications/email-sync/status")
def email_sync_status():
    return {
        "imap_configured": bool(settings.imap_email and settings.imap_app_password),
        "imap_host": settings.imap_host,
        "read_only": True,
    }


@router.post("/applications/sync-email")
def sync_applications_from_email(req: EmailSyncRequest, db: Session = Depends(get_db)):
    student_id = _resolve_active_student_id(db, req.student_id)
    if req.mode == "imap":
        if not (settings.imap_email and settings.imap_app_password):
            raise HTTPException(
                status_code=400,
                detail="IMAP_EMAIL and IMAP_APP_PASSWORD are not configured in .env. Add them for read-only inbox sync, or paste an email below.",
            )
        raw_emails = fetch_recent_imap_emails(
            host=settings.imap_host,
            port=settings.imap_port,
            email_addr=settings.imap_email,
            password=settings.imap_app_password,
            days_back=req.days_back,
        )
    else:
        if not (req.subject.strip() or req.body.strip()):
            raise HTTPException(status_code=400, detail="Provide an email subject or body to classify.")
        raw_emails = [
            {
                "sender": req.sender,
                "subject": req.subject,
                "body": req.body,
                "received_date": req.received_date or date.today().isoformat(),
            }
        ]

    student_apps = db.query(Application).filter(Application.student_id == student_id).all()
    apps_by_comp_key = {normalize_company_key(a.company_name): a for a in student_apps if normalize_company_key(a.company_name)}
    synced_updates: List[Dict[str, Any]] = []
    scanned_count = len(raw_emails)

    for em in raw_emails:
        cls = classify_application_email(
            subject=em.get("subject", ""),
            body=em.get("body", ""),
            sender=em.get("sender", ""),
            received_date=em.get("received_date"),
        )
        if not cls.get("matched"):
            continue

        ck = normalize_company_key(cls["company_name"])
        target = apps_by_comp_key.get(ck)
        if not target and len(ck) >= 4:
            for existing_k, row in apps_by_comp_key.items():
                if len(existing_k) >= 4 and (ck in existing_k or existing_k in ck):
                    target = row
                    break

        ev_date = cls["event_date"]
        new_stage = cls["process_stage"]
        new_status = cls["status"]
        event = {
            "date": ev_date,
            "stage": new_stage,
            "platform": cls["source_platform"],
            "note": f"Email sync ({cls['signal']}): {new_stage}",
        }

        if target:
            cur_rank = STAGE_ORDER.get(target.process_stage or target.status, 0)
            new_rank = STAGE_ORDER.get(new_stage, 1)
            if new_rank >= cur_rank:
                target.status = new_status
                target.process_stage = new_stage
                target.next_action = cls["next_action"]
                if not target.applied_date and new_status in ("Applied", "Interviewing", "Offer", "Rejected"):
                    target.applied_date = ev_date
                if new_status in ("Applied", "Interviewing") and not target.follow_up_date:
                    target.follow_up_date = default_follow_up_date(ev_date, days=5)
                elif new_status in ("Offer", "Rejected"):
                    target.follow_up_date = None
            target.history = list(target.history or []) + [event]
            action_kind = "updated"
        else:
            fup = default_follow_up_date(ev_date, days=5) if new_status in ("Applied", "Interviewing") else None
            target = Application(
                student_id=student_id,
                company_name=cls["company_name"],
                role_title=cls["role_title"],
                source_platform=cls["source_platform"],
                status=new_status,
                process_stage=new_stage,
                applied_date=ev_date,
                follow_up_date=fup,
                next_action=cls["next_action"],
                history=[event],
                notes=f"Auto-synced from recruitment email: {em.get('subject', '')[:180]}",
            )
            db.add(target)
            db.flush()
            if ck:
                apps_by_comp_key[ck] = target
            action_kind = "created"

        synced_updates.append(
            {
                "action": action_kind,
                "application_id": target.id,
                "company_name": target.company_name,
                "role_title": target.role_title,
                "status": target.status,
                "process_stage": target.process_stage,
                "source_platform": target.source_platform,
                "event_date": ev_date,
            }
        )

    db.commit()
    return {
        "scanned_emails": scanned_count,
        "matched_updates": len(synced_updates),
        "updates": synced_updates,
    }


# ── Phase 6: IIITDM Jabalpur Community Mode & Automation Workflow ─────────────
@router.patch("/students/{student_id}/privacy")
def update_student_privacy(student_id: str, req: StudentPrivacyUpdate, db: Session = Depends(get_db)):
    st = db.query(Student).filter(Student.id == student_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found")
    st.opt_in_community_share = req.opt_in_community_share
    if req.preferred_roles is not None:
        st.preferred_roles = req.preferred_roles
    if req.preferred_locations is not None:
        st.preferred_locations = req.preferred_locations
    db.commit()
    return {"student_id": st.id, "opt_in_community_share": st.opt_in_community_share}


@router.post("/community/posts", response_model=CommunityPostRead, status_code=status.HTTP_201_CREATED)
def create_community_post(req: CommunityPostCreate, db: Session = Depends(get_db)):
    st = db.query(Student).filter(Student.id == req.student_id).first() if req.student_id else db.query(Student).first()
    if not st:
        raise HTTPException(status_code=400, detail="Create or load a student profile first")

    # Never expose private email/phone; only expose name if explicitly opted in
    alias = f"{st.full_name} ({st.branch or 'IIITDMJ'})" if st.opt_in_community_share else "IIITDMJ Student (Anonymous)"
    ver_res = VerificationAgent().run_with_retry(
        job_payload={
            "title": req.title,
            "company_name": req.company_name,
            "description_text": req.notes,
            "application_url": req.application_url,
            "source_url": req.application_url,
            "source_platform": "community_share",
        },
        check_live_url=False,
    )
    post = CommunityPost(
        student_id=st.id,
        author_alias=alias,
        title=req.title,
        company_name=req.company_name,
        location=req.location,
        role_category=req.role_category,
        application_url=req.application_url,
        verification_status=ver_res.data["verification_status"],
        notes=req.notes,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return CommunityPostRead.model_validate(post, from_attributes=True)


@router.get("/community/posts", response_model=List[CommunityPostRead])
def list_community_posts(db: Session = Depends(get_db)):
    rows = db.query(CommunityPost).order_by(CommunityPost.upvotes.desc(), CommunityPost.created_at.desc()).all()
    return [CommunityPostRead.model_validate(r, from_attributes=True) for r in rows]


@router.post("/community/posts/{post_id}/upvote", response_model=CommunityPostRead)
def upvote_community_post(post_id: str, db: Session = Depends(get_db)):
    post = db.query(CommunityPost).filter(CommunityPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Community post not found")
    post.upvotes += 1
    db.commit()
    db.refresh(post)
    return CommunityPostRead.model_validate(post, from_attributes=True)


@router.get("/community/analytics")
def community_analytics(db: Session = Depends(get_db)):
    """Anonymous aggregate analytics across IIITDMJ cohorts — never exposes private resumes/PII."""
    total_students = db.query(Student).count()
    opted_in_peers = (
        db.query(Student)
        .filter(Student.opt_in_community_share.is_(True))
        .all()
    )
    jobs = db.query(Job).all()
    by_city: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for j in jobs:
        by_city[j.location] = by_city.get(j.location, 0) + 1
        by_status[j.verification_status] = by_status.get(j.verification_status, 0) + 1
    return {
        "total_registered_profiles": total_students,
        "opted_in_shared_peers": [
            {
                "full_name": s.full_name,
                "college": s.college,
                "branch": s.branch,
                "graduation_year": s.graduation_year,
                "preferred_locations": s.preferred_locations,
            }
            for s in opted_in_peers
        ],
        "opportunities_by_city": by_city,
        "opportunities_by_verification": by_status,
        "total_applications_tracked": db.query(Application).count(),
        "total_community_shares": db.query(CommunityPost).count(),
    }


@router.post("/workflow/run")
def run_full_workflow(req: AutomationWorkflowRequest, db: Session = Depends(get_db)):
    orchestrator = CentralOrchestrator(db)
    try:
        return orchestrator.run_full_automation_workflow(
            resume_id=req.resume_id,
            cities=req.cities,
            include_live_web=req.include_live_web,
            generate_top_drafts=req.generate_top_drafts,
        )
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _verify_optional_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> None:
    expected = (settings.campushire_api_key or "").strip()
    if expected and x_api_key != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing X-API-Key header.")


class AgentRunPipelineRequest(BaseModel):
    resume_id: Optional[str] = None
    resume_text: Optional[str] = Field(default=None, description="Optional raw resume text if no resume_id is provided.")
    student_name: Optional[str] = None
    job_url: Optional[str] = None
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    job_description: Optional[str] = None
    cities: List[str] = Field(default_factory=lambda: ["Bengaluru", "Hyderabad", "Pune", "Remote India"])
    top_k: int = Field(default=5, ge=1, le=20)
    include_tailored_resume: bool = True
    include_outreach_draft: bool = True


@router.get("/agent/manifest")
def get_agent_manifest(_: None = Depends(_verify_optional_api_key)):
    """Machine-readable tool manifest for external AI agents (Claude, GPT, LangChain, Antigravity, MCP)."""
    return {
        "name": "CampusHire AI",
        "version": "1.0.0",
        "description": "Agent-ready internship, startup & job discovery, verification, referral finder, and Jake's-Resume ATS tailoring API.",
        "auth": {
            "type": "api_key_header" if settings.campushire_api_key else "none",
            "header": "X-API-Key",
            "required": bool(settings.campushire_api_key),
        },
        "discovery_endpoints": {
            "openapi": "/openapi.json",
            "swagger_ui": "/docs",
            "llms_txt": "/llms.txt",
        },
        "tools": [
            {
                "name": "agent_run",
                "method": "POST",
                "path": "/api/v1/agent/run",
                "description": "One-call autonomous pipeline: matches verified jobs, finds warm referrers, tailors a Jake's-Resume XYZ ATS resume, and drafts outreach.",
                "input_schema": AgentRunPipelineRequest.model_json_schema(),
            },
            {
                "name": "tailor_ats_resume",
                "method": "POST",
                "path": "/api/v1/resumes/tailor",
                "description": "Tailor a verified resume for a specific job or JD using Google XYZ / KPI impact structure.",
            },
            {
                "name": "export_ats_resume",
                "method": "POST",
                "path": "/api/v1/resumes/tailor/export",
                "description": "Export tailored resume JSON to Jake's-Resume single-column DOCX or PDF.",
            },
            {
                "name": "find_referrals_by_link",
                "method": "POST",
                "path": "/api/v1/referrals/find-by-link",
                "description": "Extract company/role from a job URL and match warm LinkedIn connections + search links.",
            },
            {
                "name": "discover_jobs",
                "method": "POST",
                "path": "/api/v1/jobs/discover",
                "description": "Discover and verify internships/entry roles from Workday, Greenhouse, Lever, Ashby, Freshly-Funded Radar, Unstop, Instahyre & Internshala.",
            },
            {
                "name": "track_application",
                "method": "POST",
                "path": "/api/v1/applications",
                "description": "Log an external application with automatic 5-day follow-up reminder.",
            },
        ],
    }


@router.post("/agent/run")
def run_agent_api_pipeline(
    req: AgentRunPipelineRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_optional_api_key),
):
    """Single-call agent endpoint returning matched jobs, referrers, tailored ATS resume, and outreach draft."""
    orchestrator = CentralOrchestrator(db)

    resume = None
    if req.resume_id:
        resume = db.query(Resume).filter(Resume.id == req.resume_id).first()
        if not resume:
            raise HTTPException(status_code=404, detail=f"Resume '{req.resume_id}' not found")
    elif req.resume_text and len(req.resume_text.strip()) >= 40:
        from app.agents.resume_parser import ResumeParserAgent

        parsed_res = ResumeParserAgent()._execute(
            raw_text=req.resume_text.strip(),
            filename="agent_input.txt",
            override_name=req.student_name,
        )
        prof = parsed_res.data["structured_profile"]
        if req.student_name and not prof.get("full_name"):
            prof["full_name"] = req.student_name
        student = Student(
            full_name=prof.get("full_name") or req.student_name or "Agent Candidate",
            email=prof.get("email"),
            college=prof.get("institution") or "PDPM IIITDM Jabalpur",
            branch=prof.get("branch") or "CSE",
            graduation_year=prof.get("graduation_year") or 2027,
            preferred_locations=req.cities,
        )
        db.add(student)
        db.flush()
        embedder = get_embedding_provider()
        resume = Resume(
            student_id=student.id,
            filename="agent_input.txt",
            file_type="txt",
            raw_text=req.resume_text.strip(),
            structured_profile=prof,
            embedding_vector=embedder.embed(req.resume_text.strip()[:2500]),
            embedding_provider=embedder.name,
            parser_warnings=parsed_res.data.get("parser_warnings") or [],
        )
        db.add(resume)
        db.commit()
        db.refresh(resume)
    else:
        resume = db.query(Resume).order_by(Resume.created_at.desc()).first()
        if not resume:
            raise HTTPException(status_code=400, detail="Provide resume_id or resume_text (min 40 chars), or upload a resume first.")

    # Ensure matches exist for this resume
    matches = (
        db.query(JobMatch)
        .filter(JobMatch.resume_id == resume.id)
        .order_by(JobMatch.total_score.desc())
        .limit(req.top_k)
        .all()
    )
    if not matches and db.query(Job).count() > 0:
        orchestrator.compute_matches(resume.id)
        matches = (
            db.query(JobMatch)
            .filter(JobMatch.resume_id == resume.id)
            .order_by(JobMatch.total_score.desc())
            .limit(req.top_k)
            .all()
        )

    jobs_by_id = {j.id: j for j in db.query(Job).all()}
    top_jobs = []
    for m in matches:
        j = jobs_by_id.get(m.job_id)
        if not j:
            continue
        top_jobs.append(
            {
                "job_id": j.id,
                "title": j.title,
                "company_name": j.company_name,
                "location": j.location,
                "source_platform": j.source_platform,
                "verification_status": j.verification_status,
                "stipend_text": j.stipend_text,
                "application_url": j.application_url,
                "total_score": m.total_score,
                "match_reasons": m.match_reasons,
                "missing_skills": m.missing_skills,
            }
        )

    # Target job context for tailoring & referrals
    target_comp = (req.company_name or "").strip()
    target_role = (req.job_title or "").strip()
    target_jd = (req.job_description or "").strip()
    target_url = (req.job_url or "").strip()
    target_job_id: Optional[str] = None
    target_skills: List[str] = []

    if target_url and (not target_comp or not target_role):
        extracted = extract_job_context_from_url(target_url)
        target_comp = target_comp or extracted.get("company_name") or ""
        target_role = target_role or extracted.get("role_title") or ""

    if not target_comp and top_jobs:
        best = top_jobs[0]
        target_job_id = best["job_id"]
        target_comp = best["company_name"]
        target_role = best["title"]
        target_url = best["application_url"]
        j_obj = jobs_by_id.get(target_job_id)
        if j_obj:
            target_jd = j_obj.description_text
            target_skills = j_obj.required_skills or []

    # Warm referrals for target company
    referrals_out: Dict[str, Any] = {"company": target_comp, "matches": [], "linkedin_search_links": []}
    if target_comp:
        norm_key = normalize_company_key(target_comp)
        conns = db.query(LinkedInConnection).all()
        matched_conns = [
            c
            for c in conns
            if norm_key and (norm_key in normalize_company_key(c.company) or normalize_company_key(c.company) in norm_key)
        ]
        referrals_out["matches"] = [
            {
                "full_name": c.full_name,
                "company": c.company,
                "position": c.position,
                "category": c.category,
                "profile_url": normalize_linkedin_profile_url(c.profile_url, c.full_name, c.company),
                "search_url": build_linkedin_person_search_url(c.full_name, c.company),
            }
            for c in matched_conns[:8]
        ]
        referrals_out["linkedin_search_links"] = build_linkedin_people_search_links(target_comp, target_role or "Software Engineer")

    # Tailor ATS resume
    tailored_out: Optional[Dict[str, Any]] = None
    if req.include_tailored_resume and (target_comp or target_role or target_jd):
        t_res = ResumeTailorAgent()._execute(
            profile=resume.structured_profile,
            raw_text=resume.raw_text,
            job_title=target_role or "Software Engineer Intern",
            company_name=target_comp or "Target Startup",
            job_description=target_jd or f"{target_role} at {target_comp}",
            required_skills=target_skills,
        )
        tailored_out = t_res.data

    # Outreach draft (human approval required, never auto-sent)
    outreach_out: Optional[Dict[str, Any]] = None
    if req.include_outreach_draft and target_comp:
        d_res = orchestrator.create_outreach_draft(
            resume_id=resume.id,
            channel="founder_outreach" if "startup" in (target_jd or "").lower() else "recruiter_email",
            recipient_name=referrals_out["matches"][0]["full_name"] if referrals_out["matches"] else "Hiring Team",
            recipient_company=target_comp,
            job_id=target_job_id,
        )
        outreach_out = {
            "draft_id": d_res.id,
            "subject": d_res.subject,
            "body": d_res.body,
            "approval_status": d_res.approval_status,
        }

    return {
        "status": "ok",
        "resume_id": resume.id,
        "candidate": {
            "full_name": resume.structured_profile.get("full_name"),
            "institution": resume.structured_profile.get("institution"),
            "skills_count": len(
                (resume.structured_profile.get("programming_languages") or [])
                + (resume.structured_profile.get("frameworks_and_tools") or [])
            ),
        },
        "top_matched_jobs": top_jobs,
        "referral_targets": referrals_out,
        "tailored_ats_resume": tailored_out,
        "outreach_draft": outreach_out,
        "links": {
            "openapi_url": "/openapi.json",
            "llms_txt_url": "/llms.txt",
            "export_url": "/api/v1/resumes/tailor/export",
        },
    }


@router.get("/privacy/status")
def get_privacy_security_status(db: Session = Depends(get_db)):
    """Report server encryption-at-rest posture, zero-AI-training policy, and ephemeral client cache spec."""
    from app.core.security import ZERO_AI_TRAINING_POLICY

    resumes_total = db.query(Resume).count()
    raw_rows = db.execute(text("SELECT raw_text FROM resumes")).fetchall()
    resumes_encrypted = sum(1 for row in raw_rows if isinstance(row[0], str) and row[0].startswith("enc:v1:"))
    drafts_total = db.query(OutreachDraft).count()
    apps_total = db.query(Application).count()

    return {
        "encryption_at_rest": {
            "enabled": True,
            "algorithm": "AES-128-CBC + HMAC-SHA256 (Fernet v1)",
            "encrypted_fields": [
                "resumes.raw_text",
                "resumes.structured_profile",
                "outreach_drafts.body",
                "applications.notes",
                "linkedin_connections.email",
            ],
            "resumes_encrypted": resumes_encrypted,
            "resumes_total": resumes_total,
            "all_resumes_encrypted": resumes_encrypted == resumes_total,
        },
        "storage_architecture": {
            "client_browser": "Ephemeral sessionStorage only with 30-min TTL (auto-clears on tab close or manual purge)",
            "server_cloud_db": "Encrypted SQLAlchemy storage (PostgreSQL in production / local encrypted SQLite in dev)",
            "user_data_ownership": "Private per student_id; never sold, shared across tenants, or used for model training",
        },
        "ai_training_policy": ZERO_AI_TRAINING_POLICY,
        "vault_counts": {
            "resumes": resumes_total,
            "outreach_drafts": drafts_total,
            "applications": apps_total,
        },
    }


@router.post("/privacy/encrypt-vault")
def encrypt_legacy_vault_records(db: Session = Depends(get_db), _: None = Depends(_verify_optional_api_key)):
    """Re-bind all user records so any legacy unencrypted rows are encrypted at rest immediately."""
    re_encrypted = {"resumes": 0, "outreach_drafts": 0, "applications": 0, "linkedin_connections": 0}
    for r in db.query(Resume).all():
        r.raw_text = str(r.raw_text or "")
        r.structured_profile = dict(r.structured_profile or {})
        flag_modified(r, "raw_text")
        flag_modified(r, "structured_profile")
        re_encrypted["resumes"] += 1
    for d in db.query(OutreachDraft).all():
        d.body = str(d.body or "")
        flag_modified(d, "body")
        re_encrypted["outreach_drafts"] += 1
    for a in db.query(Application).all():
        a.notes = str(a.notes or "")
        flag_modified(a, "notes")
        re_encrypted["applications"] += 1
    for c in db.query(LinkedInConnection).all():
        if c.email:
            c.email = str(c.email)
            flag_modified(c, "email")
            re_encrypted["linkedin_connections"] += 1
    db.commit()
    return {"status": "encrypted", "algorithm": "Fernet AES-128-CBC + HMAC-SHA256", "records_processed": re_encrypted}


@router.get("/privacy/export-vault")
def export_user_privacy_vault(
    student_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: None = Depends(_verify_optional_api_key),
):
    """Export user's own private records (decrypted in-flight over TLS) for portability."""
    resumes_q = db.query(Resume)
    apps_q = db.query(Application)
    drafts_q = db.query(OutreachDraft)
    if student_id:
        resumes_q = resumes_q.filter(Resume.student_id == student_id)
        apps_q = apps_q.filter(Application.student_id == student_id)
        drafts_q = drafts_q.filter(OutreachDraft.student_id == student_id)
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "student_id": student_id or "all_local_vault",
        "resumes": [
            {"id": r.id, "filename": r.filename, "structured_profile": r.structured_profile}
            for r in resumes_q.all()
        ],
        "applications": [
            {
                "id": a.id,
                "company_name": a.company_name,
                "role_title": a.role_title,
                "process_stage": a.process_stage,
                "applied_date": a.applied_date,
                "follow_up_date": a.follow_up_date,
                "notes": a.notes,
            }
            for a in apps_q.all()
        ],
        "outreach_drafts": [
            {
                "id": d.id,
                "recipient_company": d.recipient_company,
                "subject": d.subject,
                "body": d.body,
                "approval_status": d.approval_status,
            }
            for d in drafts_q.all()
        ],
    }


@router.delete("/privacy/purge")
def purge_user_privacy_vault(
    student_id: str = Query(..., description="Student ID whose private vault records should be permanently deleted."),
    db: Session = Depends(get_db),
    _: None = Depends(_verify_optional_api_key),
):
    """Permanently delete a specific user's resumes, drafts, referrals, and tracked applications."""
    r_del = db.query(Resume).filter(Resume.student_id == student_id).delete()
    a_del = db.query(Application).filter(Application.student_id == student_id).delete()
    d_del = db.query(OutreachDraft).filter(OutreachDraft.student_id == student_id).delete()
    c_del = db.query(LinkedInConnection).filter(LinkedInConnection.student_id == student_id).delete()
    db.commit()
    return {
        "status": "purged",
        "student_id": student_id,
        "deleted": {"resumes": r_del, "applications": a_del, "outreach_drafts": d_del, "connections": c_del},
    }


class InterviewPrepRequest(BaseModel):
    resume_id: Optional[str] = None
    job_id: Optional[str] = None
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    job_description: Optional[str] = None


@router.post("/interview/prep")
def generate_interview_prep(
    req: InterviewPrepRequest,
    db: Session = Depends(get_db),
    _: None = Depends(_verify_optional_api_key),
):
    """Generate project-defense questions & missing-skill prep strictly from real resume + JD context."""
    from app.agents.resume_tailor import _extract_jd_keywords

    resume = (
        db.query(Resume).filter(Resume.id == req.resume_id).first()
        if req.resume_id
        else db.query(Resume).order_by(Resume.created_at.desc()).first()
    )
    if not resume:
        raise HTTPException(status_code=404, detail="No resume found for interview prep.")

    job = db.query(Job).filter(Job.id == req.job_id).first() if req.job_id else None
    comp = (job.company_name if job else req.company_name) or "Target Company"
    role = (job.title if job else req.job_title) or "Software Engineer"
    jd = (job.description_text if job else req.job_description) or role
    req_skills = (job.required_skills if job else []) or []

    prof = resume.structured_profile or {}
    cand_skills = (
        (prof.get("programming_languages") or [])
        + (prof.get("frameworks_and_tools") or [])
        + (prof.get("domains_and_concepts") or [])
    )
    cand_low = {s.lower() for s in cand_skills}
    jd_kw = _extract_jd_keywords(role, jd, req_skills)
    matched = [k for k in jd_kw if k.lower() in cand_low or k.lower() in (resume.raw_text or "").lower()]
    missing = [k for k in jd_kw if k not in matched]

    projects = prof.get("projects") or []
    project_questions: List[Dict[str, str]] = []
    for p in projects[:3]:
        ptitle = p.get("title") or "Your Project"
        ptech = ", ".join(p.get("technologies") or cand_skills[:4]) or "your stack"
        project_questions.append(
            {
                "project": ptitle,
                "question": f"Walk through the architecture of '{ptitle}' ({ptech}). What bottleneck or edge case did you solve, and how did you measure its performance?",
                "why_asked": f"Connects your verified project '{ptitle}' directly to {comp}'s {role} requirements.",
            }
        )

    is_early_startup = bool(job and job.source_platform == "freshly_funded_radar") or "seed" in jd.lower() or "founding" in role.lower()
    rounds = (
        [
            "Round 1: 30-min Founder / CTO Architecture & Project Deep-Dive (defend your past projects & OSS PRs)",
            "Round 2: Practical Build / Take-Home Feature (API, debugging, schema design over LeetCode trivia)",
            "Round 3: Culture, Ownership & Equity/Offer Clarification",
        ]
        if is_early_startup
        else [
            "Round 1: Online Assessment (DSA arrays/trees/graphs/DP + SQL/CS fundamentals)",
            "Round 2: Technical Interview 1 (Coding + OS/DBMS/CN + resume project deep-dive)",
            "Round 3: Technical / Hiring Manager Round (System tradeoffs, scalability & behavioral STAR)",
        ]
    )

    return {
        "company_name": comp,
        "role_title": role,
        "matched_skills": matched[:10],
        "missing_skill_gaps": missing[:8],
        "project_defense_questions": project_questions,
        "round_breakdown": rounds,
        "zero_training_notice": "Generated ephemerally from your encrypted vault for your session only — never retained for model training.",
    }
