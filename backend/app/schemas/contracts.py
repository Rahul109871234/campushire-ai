"""Pydantic schemas for agents, Phases 1-6 API contracts."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AgentResult(BaseModel):
    agent_name: str
    status: Literal["success", "partial", "failed"]
    data: Dict[str, Any] = Field(default_factory=dict)
    logs: List[Dict[str, Any]] = Field(default_factory=list)
    source_references: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    duration_ms: int = 0


class ProjectItem(BaseModel):
    title: str
    description: str = ""
    technologies: List[str] = Field(default_factory=list)


class ExperienceItem(BaseModel):
    role: str
    organization: str
    duration: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)


class StructuredResumeProfile(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    institution: Optional[str] = None
    degree: Optional[str] = None
    branch: Optional[str] = None
    graduation_year: Optional[int] = None
    cgpa: Optional[str] = None
    programming_languages: List[str] = Field(default_factory=list)
    frameworks_and_tools: List[str] = Field(default_factory=list)
    domains_and_concepts: List[str] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    experience: List[ExperienceItem] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    preferred_locations: List[str] = Field(default_factory=list)
    availability_duration: Optional[str] = None
    target_roles: List[str] = Field(default_factory=list)


class ResumeResponse(BaseModel):
    id: str
    student_id: str
    filename: str
    file_type: str
    structured_profile: StructuredResumeProfile
    embedding_dimension: int
    embedding_provider: str
    parser_warnings: List[str]
    created_at: datetime


class TailorResumeRequest(BaseModel):
    resume_id: Optional[str] = None
    job_id: Optional[str] = None
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    job_description: Optional[str] = None


class TailorResumeExportRequest(BaseModel):
    format: Literal["docx", "pdf"] = "docx"
    tailored_resume: Dict[str, Any]


class JobVerificationRead(BaseModel):
    id: str
    status: Literal["Verified", "Listed", "Unverified", "Expired"]
    http_status: Optional[int] = None
    checks_passed: List[str] = Field(default_factory=list)
    fraud_flags: List[str] = Field(default_factory=list)
    checked_url: str
    verified_at: datetime


class JobRead(BaseModel):
    id: str
    title: str
    role_category: str
    company_name: str
    company_domain: Optional[str] = None
    location: str
    is_remote_india: bool
    employment_type: str
    internship_duration: Optional[str] = None
    stipend_text: Optional[str] = None
    eligibility_criteria: Optional[str] = None
    eligible_grad_years: List[int] = Field(default_factory=list)
    required_skills: List[str] = Field(default_factory=list)
    description_text: str = ""
    application_deadline: Optional[str] = None
    application_url: str
    source_url: str
    source_platform: str
    verification_status: Literal["Verified", "Listed", "Unverified", "Expired"]
    verification_notes: List[str] = Field(default_factory=list)
    is_suspicious: bool
    discovered_at: datetime
    last_verified_at: Optional[datetime] = None


class JobDiscoverRequest(BaseModel):
    cities: List[str] = Field(
        default_factory=lambda: ["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Remote India"]
    )
    roles: List[str] = Field(default_factory=list)
    greenhouse_boards: List[str] = Field(default_factory=list)
    lever_boards: List[str] = Field(default_factory=list)
    include_live_web: bool = False
    include_curated_seeds: bool = True
    check_live_urls: bool = False
    max_per_source: int = 15


class JobVerifyPayloadRequest(BaseModel):
    title: str
    company_name: str
    location: str = "Bengaluru"
    description_text: str = ""
    application_url: str
    source_url: str
    source_platform: str = "company_careers"
    application_deadline: Optional[str] = None
    recruiter_email: Optional[str] = None
    check_live_url: bool = False


class JobDiscoverResponse(BaseModel):
    discovered_count: int
    newly_saved_count: int
    duplicates_skipped: int
    verified_count: int
    listed_count: int
    unverified_count: int
    expired_count: int
    suspicious_flagged_count: int
    source_references: List[str]
    jobs: List[JobRead]


# ── Phase 3: AI Job Matching ──────────────────────────────────────────────────
class MatchWeights(BaseModel):
    skills: float = 0.30
    projects: float = 0.25
    role: float = 0.20
    eligibility: float = 0.15
    location: float = 0.10


class ComputeMatchesRequest(BaseModel):
    resume_id: Optional[str] = None
    weights: Optional[MatchWeights] = None
    include_unverified: bool = False


class JobMatchRead(BaseModel):
    id: str
    resume_id: str
    job_id: str
    total_score: float
    skill_score: float
    project_score: float
    role_score: float
    eligibility_score: float
    location_score: float
    weights_used: Dict[str, float]
    match_reasons: List[str]
    missing_skills: List[str]
    eligibility_concerns: List[str]
    recommended_prep: List[str]
    priority: Literal["High", "Medium", "Low"]
    disclaimer: str
    job: Optional[JobRead] = None


# ── Phase 4: Startups & Referral Network ──────────────────────────────────────
class StartupDiscoverRequest(BaseModel):
    cities: List[str] = Field(default_factory=lambda: ["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR"])
    sectors: List[str] = Field(default_factory=list)
    resume_id: Optional[str] = None
    include_live_web: bool = False
    max_search_results: int = 15


class StartupRead(BaseModel):
    id: str
    name: str
    website: str
    city: str
    sector: str
    product_description: Optional[str] = None
    founders: List[str] = Field(default_factory=list)
    engineering_leadership: List[str] = Field(default_factory=list)
    tech_stack: List[str] = Field(default_factory=list)
    careers_url: Optional[str] = None
    public_recruiting_contact: Optional[str] = None
    source_url: str = ""
    skill_overlap_score: float = 0.0
    matching_skills: List[str] = Field(default_factory=list)
    open_jobs_count: int = 0


class LinkedInConnectionRead(BaseModel):
    id: str
    full_name: str
    company: str
    position: str
    profile_url: str
    search_url: Optional[str] = None
    email: Optional[str] = None
    category: str
    relationship_context: Optional[str] = None


class ReferralMatchRead(BaseModel):
    id: str
    connection: LinkedInConnectionRead
    company_name: str
    job_id: Optional[str] = None
    relevance_score: float
    score_breakdown: Dict[str, float]
    rationale: str


class ReferralLinkSearchRequest(BaseModel):
    job_url: str = ""
    company_name: Optional[str] = None
    role_title: Optional[str] = None
    student_id: Optional[str] = None
    include_shared_network: bool = True


# ── Phase 5: Outreach Copilot & Application Tracker ───────────────────────────
OutreachChannel = Literal[
    "linkedin_connection",
    "referral_request",
    "founder_outreach",
    "recruiter_email",
    "follow_up",
    "community_post",
]


class OutreachGenerateRequest(BaseModel):
    resume_id: Optional[str] = None
    channel: OutreachChannel
    job_id: Optional[str] = None
    startup_id: Optional[str] = None
    connection_id: Optional[str] = None
    recipient_name: str = ""
    recipient_role: str = ""
    recipient_company: str = ""
    relationship_note: Optional[str] = None


class OutreachDraftRead(BaseModel):
    id: str
    channel: str
    recipient_name: str
    recipient_role: str
    recipient_company: str
    subject: Optional[str] = None
    body: str
    approval_status: str
    approved_at: Optional[datetime] = None
    created_at: datetime


class OutreachDraftUpdateRequest(BaseModel):
    recipient_name: Optional[str] = None
    recipient_role: Optional[str] = None
    recipient_company: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


class ApplicationCreateRequest(BaseModel):
    student_id: Optional[str] = None
    job_id: Optional[str] = None
    company_name: str = ""
    role_title: str = ""
    source_platform: Optional[str] = None
    application_url: Optional[str] = None
    status: Literal["Saved", "Applied", "Interviewing", "Offer", "Rejected"] = "Saved"
    process_stage: Optional[str] = None
    applied_date: Optional[str] = None
    recruiter_contact: Optional[str] = None
    referral_status: str = "None"
    interview_date: Optional[str] = None
    follow_up_date: Optional[str] = None
    auto_remind_days: int = 5
    next_action: Optional[str] = None
    notes: str = ""


class ApplicationUpdateRequest(BaseModel):
    status: Optional[Literal["Saved", "Applied", "Interviewing", "Offer", "Rejected"]] = None
    process_stage: Optional[str] = None
    source_platform: Optional[str] = None
    application_url: Optional[str] = None
    applied_date: Optional[str] = None
    recruiter_contact: Optional[str] = None
    referral_status: Optional[str] = None
    interview_date: Optional[str] = None
    follow_up_date: Optional[str] = None
    next_action: Optional[str] = None
    notes: Optional[str] = None


class ApplicationRead(BaseModel):
    id: str
    student_id: str
    job_id: Optional[str] = None
    company_name: str
    role_title: str
    source_platform: str = "CampusHire AI"
    application_url: Optional[str] = None
    status: str
    process_stage: str = "Saved"
    applied_date: Optional[str] = None
    recruiter_contact: Optional[str] = None
    referral_status: str
    interview_date: Optional[str] = None
    follow_up_date: Optional[str] = None
    follow_up_due: bool = False
    days_until_follow_up: Optional[int] = None
    next_action: Optional[str] = None
    history: List[Dict[str, Any]] = Field(default_factory=list)
    notes: str
    created_at: datetime
    updated_at: datetime


class EmailSyncRequest(BaseModel):
    student_id: Optional[str] = None
    mode: Literal["imap", "parse_text"] = "imap"
    days_back: int = 30
    sender: str = ""
    subject: str = ""
    body: str = ""
    received_date: Optional[str] = None


# ── Phase 6: IIITDMJ Community Mode ───────────────────────────────────────────
class StudentPrivacyUpdate(BaseModel):
    opt_in_community_share: bool
    preferred_roles: Optional[List[str]] = None
    preferred_locations: Optional[List[str]] = None


class CommunityPostCreate(BaseModel):
    student_id: Optional[str] = None
    title: str
    company_name: str
    location: str = "Bengaluru"
    role_category: str = "Software Development Engineer Intern"
    application_url: str
    notes: str = ""


class CommunityPostRead(BaseModel):
    id: str
    author_alias: str
    title: str
    company_name: str
    location: str
    role_category: str
    application_url: str
    verification_status: str
    notes: str
    upvotes: int
    created_at: datetime


class AutomationWorkflowRequest(BaseModel):
    resume_id: Optional[str] = None
    cities: List[str] = Field(default_factory=lambda: ["Bengaluru", "Hyderabad", "Pune", "Remote India"])
    include_live_web: bool = False
    generate_top_drafts: int = 3
