"""SQLAlchemy ORM models covering Phases 1 through 6."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.security import EncryptedJSON, EncryptedText


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Student(Base):
    __tablename__ = "students"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    college: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    degree: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    branch: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    graduation_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    preferred_locations: Mapped[List[str]] = mapped_column(JSON, default=list)
    preferred_roles: Mapped[List[str]] = mapped_column(JSON, default=list)
    opt_in_community_share: Mapped[bool] = mapped_column(Boolean, default=False)
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(40), default="student")
    dpdp_consent_given: Mapped[bool] = mapped_column(Boolean, default=False)
    dpdp_consent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    resumes: Mapped[List["Resume"]] = relationship(back_populates="student", cascade="all, delete-orphan")


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    raw_text: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    structured_profile: Mapped[Dict[str, Any]] = mapped_column(EncryptedJSON(), nullable=False)
    embedding_vector: Mapped[List[float]] = mapped_column(JSON, default=list)
    embedding_provider: Mapped[str] = mapped_column(String(80), default="local_deterministic_ngram_hash")
    parser_warnings: Mapped[List[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    student: Mapped["Student"] = relationship(back_populates="resumes")


class Startup(Base):
    __tablename__ = "startups"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    website: Mapped[str] = mapped_column(String(500), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    sector: Mapped[str] = mapped_column(String(120), default="Software")
    product_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    founders: Mapped[List[str]] = mapped_column(JSON, default=list)
    engineering_leadership: Mapped[List[str]] = mapped_column(JSON, default=list)
    tech_stack: Mapped[List[str]] = mapped_column(JSON, default=list)
    careers_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    public_recruiting_contact: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_url: Mapped[str] = mapped_column(String(500), default="")
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    jobs: Mapped[List["Job"]] = relationship(back_populates="startup")


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dedup_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    startup_id: Mapped[Optional[str]] = mapped_column(ForeignKey("startups.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    role_category: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    company_domain: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    location: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    is_remote_india: Mapped[bool] = mapped_column(Boolean, default=False)
    employment_type: Mapped[str] = mapped_column(String(60), default="Internship")
    internship_duration: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    stipend_text: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    eligibility_criteria: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    eligible_grad_years: Mapped[List[int]] = mapped_column(JSON, default=list)
    required_skills: Mapped[List[str]] = mapped_column(JSON, default=list)
    description_text: Mapped[str] = mapped_column(Text, default="")
    application_deadline: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    application_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_platform: Mapped[str] = mapped_column(String(80), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="Unverified", index=True)
    verification_notes: Mapped[List[str]] = mapped_column(JSON, default=list)
    is_suspicious: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    embedding_vector: Mapped[List[float]] = mapped_column(JSON, default=list)

    startup: Mapped[Optional["Startup"]] = relationship(back_populates="jobs")
    verifications: Mapped[List["JobVerification"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class JobVerification(Base):
    __tablename__ = "job_verifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    checks_passed: Mapped[List[str]] = mapped_column(JSON, default=list)
    fraud_flags: Mapped[List[str]] = mapped_column(JSON, default=list)
    checked_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    job: Mapped["Job"] = relationship(back_populates="verifications")


class JobMatch(Base):
    __tablename__ = "job_matches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    resume_id: Mapped[str] = mapped_column(ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    skill_score: Mapped[float] = mapped_column(Float, default=0.0)
    project_score: Mapped[float] = mapped_column(Float, default=0.0)
    role_score: Mapped[float] = mapped_column(Float, default=0.0)
    eligibility_score: Mapped[float] = mapped_column(Float, default=0.0)
    location_score: Mapped[float] = mapped_column(Float, default=0.0)
    weights_used: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict)
    match_reasons: Mapped[List[str]] = mapped_column(JSON, default=list)
    missing_skills: Mapped[List[str]] = mapped_column(JSON, default=list)
    eligibility_concerns: Mapped[List[str]] = mapped_column(JSON, default=list)
    recommended_prep: Mapped[List[str]] = mapped_column(JSON, default=list)
    priority: Mapped[str] = mapped_column(String(20), default="Medium")
    disclaimer: Mapped[str] = mapped_column(
        String(255),
        default="Alignment score only; does not represent hiring probability.",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class LinkedInConnection(Base):
    __tablename__ = "linkedin_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    company: Mapped[str] = mapped_column(String(200), default="")
    position: Mapped[str] = mapped_column(String(255), default="")
    profile_url: Mapped[str] = mapped_column(String(500), default="")
    email: Mapped[Optional[str]] = mapped_column(EncryptedText(), nullable=True)
    category: Mapped[str] = mapped_column(String(80), default="Startup ecosystem contact")
    relationship_context: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ReferralMatch(Base):
    __tablename__ = "referral_matches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    connection_id: Mapped[str] = mapped_column(
        ForeignKey("linkedin_connections.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[Optional[str]] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    relevance_score: Mapped[float] = mapped_column(Float, nullable=False)
    score_breakdown: Mapped[Dict[str, float]] = mapped_column(JSON, default=dict)
    rationale: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class OutreachDraft(Base):
    __tablename__ = "outreach_drafts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[Optional[str]] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    startup_id: Mapped[Optional[str]] = mapped_column(ForeignKey("startups.id", ondelete="SET NULL"), nullable=True)
    connection_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("linkedin_connections.id", ondelete="SET NULL"), nullable=True
    )
    channel: Mapped[str] = mapped_column(String(60), nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(200), default="")
    recipient_role: Mapped[str] = mapped_column(String(200), default="")
    recipient_company: Mapped[str] = mapped_column(String(200), default="")
    subject: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    body: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending_review")
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[Optional[str]] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    role_title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_platform: Mapped[str] = mapped_column(String(80), default="CampusHire AI")
    application_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="Saved")
    process_stage: Mapped[str] = mapped_column(String(80), default="Saved")
    applied_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    recruiter_contact: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    referral_status: Mapped[str] = mapped_column(String(80), default="None")
    interview_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    follow_up_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    next_action: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    history: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    notes: Mapped[str] = mapped_column(EncryptedText(), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class CommunityPost(Base):
    __tablename__ = "community_posts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), nullable=False)
    author_alias: Mapped[str] = mapped_column(String(120), default="IIITDMJ Student (Anonymous)")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="India")
    role_category: Mapped[str] = mapped_column(String(120), default="Software Development Engineer Intern")
    application_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="Listed")
    notes: Mapped[str] = mapped_column(Text, default="")
    upvotes: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="")
    logs: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list)
    source_references: Mapped[List[str]] = mapped_column(JSON, default=list)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
