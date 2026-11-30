"""End-to-end unit and integration tests for CampusHire AI Phase 1 & Phase 2."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.verification import VerificationAgent
from app.core.database import Base, get_db
from app.core.llm import cosine_similarity, get_embedding_provider
from app.main import app
from app.services.demo_profiles import build_bandari_shaurya_docx_bytes, build_bandari_shaurya_pdf_bytes
from app.services.resume_extractors import extract_text_from_bytes


@pytest.fixture()
def client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    Path(db_path).unlink(missing_ok=True)


def test_pdf_and_docx_extraction_bandari_shaurya():
    pdf_bytes = build_bandari_shaurya_pdf_bytes()
    docx_bytes = build_bandari_shaurya_docx_bytes()

    pdf_text, pdf_ext = extract_text_from_bytes(pdf_bytes, "bandari.pdf")
    docx_text, docx_ext = extract_text_from_bytes(docx_bytes, "bandari.docx")

    assert pdf_ext == "pdf"
    assert docx_ext == "docx"
    assert "Bandari Shaurya" in pdf_text
    assert "IIITDM Jabalpur" in docx_text
    assert "FastAPI" in pdf_text
    assert "POSIX Threads" in docx_text


def test_unsupported_file_rejected():
    with pytest.raises(ValueError, match="Unsupported resume format"):
        extract_text_from_bytes(b"hello", "resume.exe")


def test_embedding_semantic_alignment():
    emb = get_embedding_provider()
    student_vec = emb.embed("Python FastAPI LangChain AI Agents NLP Machine Learning PostgreSQL Redis")
    ai_job_vec = emb.embed("AI Engineering Intern Python FastAPI LangChain NLP PostgreSQL")
    vlsi_job_vec = emb.embed("VLSI RTL Design Verification Verilog SystemVerilog FPGA ASIC")

    assert len(student_vec) == 384
    assert cosine_similarity(student_vec, ai_job_vec) > cosine_similarity(student_vec, vlsi_job_vec)


def test_verification_agent_scam_expiry_and_verified_classification():
    agent = VerificationAgent()

    # 1. Official company career page -> Verified
    ok = agent.run_with_retry(
        job_payload={
            "title": "Software Development Engineer Intern",
            "company_name": "Razorpay",
            "description_text": "Build distributed systems in Python and PostgreSQL.",
            "application_url": "https://razorpay.com/jobs/",
            "source_url": "https://razorpay.com/jobs/",
            "source_platform": "company_careers",
        },
        check_live_url=False,
    )
    assert ok.data["verification_status"] == "Verified"
    assert ok.data["is_suspicious"] is False

    # 2. Credible third-party incubator/directory -> Listed
    listed = agent.run_with_retry(
        job_payload={
            "title": "AI Intern",
            "company_name": "Cohort Startup",
            "description_text": "LangChain and FastAPI agents.",
            "application_url": "https://t-hub.co/programs/",
            "source_url": "https://t-hub.co/programs/",
            "source_platform": "t_hub",
        },
        check_live_url=False,
    )
    assert listed.data["verification_status"] == "Listed"

    # 3. Payment fee scam -> Unverified & flagged suspicious
    scam = agent.run_with_retry(
        job_payload={
            "title": "Python Intern",
            "company_name": "Shady Corp",
            "description_text": "Pay a refundable registration fee of Rs 1500 to confirm internship.",
            "application_url": "https://example.org/apply",
            "source_url": "https://example.org/apply",
            "source_platform": "unknown",
        },
        check_live_url=False,
    )
    assert scam.data["verification_status"] == "Unverified"
    assert scam.data["is_suspicious"] is True
    assert len(scam.data["fraud_flags"]) >= 1

    # 4. Expired deadline -> Expired
    expired = agent.run_with_retry(
        job_payload={
            "title": "Backend Intern",
            "company_name": "Razorpay",
            "description_text": "Backend APIs",
            "application_url": "https://razorpay.com/jobs/",
            "source_url": "https://razorpay.com/jobs/",
            "source_platform": "company_careers",
            "application_deadline": "2022-05-01",
        },
        check_live_url=False,
    )
    assert expired.data["verification_status"] == "Expired"


def test_api_phase1_and_phase2_end_to_end(client: TestClient):
    # Health
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["implemented_phases"] == [1, 2, 3, 4, 5, 6]

    # Seed Bandari Shaurya PDF profile
    res = client.post("/api/v1/resumes/seed-demo")
    assert res.status_code == 201
    payload = res.json()
    profile = payload["structured_profile"]

    assert profile["full_name"] == "Bandari Shaurya"
    assert "IIITDM Jabalpur" in (profile["institution"] or "")
    assert profile["graduation_year"] == 2027
    # Zero fabrication checks
    assert profile["cgpa"] is None
    assert profile["email"] is None
    # Skills checks
    for lang in ("Python", "Java", "C++"):
        assert lang in profile["programming_languages"]
    for fw in ("React", "Node.js", "Express", "FastAPI", "Flask", "PostgreSQL", "MySQL", "MongoDB", "Redis"):
        assert fw in profile["frameworks_and_tools"]
    for loc in ("Bengaluru", "Hyderabad", "Pune", "Remote India"):
        assert loc in profile["preferred_locations"]

    # Upload a custom DOCX resume
    docx_bytes = build_bandari_shaurya_docx_bytes()
    up = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("shaurya.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up.status_code == 201
    assert len(client.get("/api/v1/resumes").json()) == 2

    # Phase 2 Discovery + Verification
    disc = client.post(
        "/api/v1/jobs/discover",
        json={
            "cities": ["Bengaluru", "Hyderabad", "Pune", "Remote India"],
            "include_live_web": False,
            "include_curated_seeds": True,
        },
    )
    assert disc.status_code == 200
    djson = disc.json()
    assert djson["discovered_count"] >= 8
    assert djson["newly_saved_count"] == djson["discovered_count"]
    assert djson["verified_count"] >= 5

    # Repeat discovery checks deduplication
    disc2 = client.post(
        "/api/v1/jobs/discover",
        json={
            "cities": ["Bengaluru", "Hyderabad", "Pune", "Remote India"],
            "include_live_web": False,
            "include_curated_seeds": True,
        },
    )
    assert disc2.status_code == 200
    assert disc2.json()["newly_saved_count"] == 0
    assert disc2.json()["duplicates_skipped"] >= djson["discovered_count"]

    # Filter jobs by city
    hyd = client.get("/api/v1/jobs", params={"city": "Hyderabad"})
    assert hyd.status_code == 200
    assert any(j["company_name"] == "Darwinbox" for j in hyd.json())

    # Audit logs recorded
    runs = client.get("/api/v1/agents/runs")
    assert runs.status_code == 200
    agent_names = {r["agent_name"] for r in runs.json()}
    assert {"ResumeParserAgent", "JobDiscoveryAgent", "VerificationAgent"}.issubset(agent_names)

    # Verify table-based DOCX upload auto-computes matches for the newly uploaded resume
    import io
    import docx as py_docx

    tdoc = py_docx.Document()
    sec = tdoc.sections[0]
    sec.header.paragraphs[0].text = "Ananya Verma | IIITDM Jabalpur | Class of 2027"
    tbl = tdoc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Skills"
    tbl.cell(0, 1).text = "Python, FastAPI, React, PostgreSQL, LangChain"
    tbl.cell(1, 0).text = "Preferred Locations"
    tbl.cell(1, 1).text = "Bengaluru, Hyderabad"
    tbuf = io.BytesIO()
    tdoc.save(tbuf)

    up_tbl = client.post(
        "/api/v1/resumes/upload",
        files={"file": ("ananya_table_resume.docx", tbuf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_tbl.status_code == 201
    up_data = up_tbl.json()
    assert up_data["file_type"] == "docx"
    assert "Python" in up_data["structured_profile"]["programming_languages"]
    assert "FastAPI" in up_data["structured_profile"]["frameworks_and_tools"]
    m_res = client.get("/api/v1/matches", params={"resume_id": up_data["id"]})
    assert m_res.status_code == 200
    assert len(m_res.json()) >= 8
