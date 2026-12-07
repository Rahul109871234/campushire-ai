"""Integration & unit tests covering Phases 3, 4, 5, and 6 (Matching, Startups, Referrals, Outreach, Tracker, Community)."""
from __future__ import annotations

import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.referral_matching import categorize_connection, parse_linkedin_connections_csv
from app.core.database import Base, get_db
from app.main import app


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
        reg = c.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Aarav Sharma",
                "email": "aarav.phase36@example.edu",
                "password": "TestPassword#2026",
                "college": "PDPM IIITDM Jabalpur",
                "branch": "CSE",
                "graduation_year": 2027,
                "dpdp_consent_given": True,
            },
        )
        assert reg.status_code == 201, reg.text
        c.headers["Authorization"] = f"Bearer {reg.json()['access_token']}"
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    Path(db_path).unlink(missing_ok=True)


def test_linkedin_csv_parsing_and_categorization():
    sample = (
        "Notes:\nLinkedIn export header\n"
        "First Name,Last Name,URL,Email Address,Company,Position,Connected On,Relationship Context\n"
        "Ananya,Verma,https://linkedin.com/in/av,,Sarvam AI,CTO,10 Oct 2026,IIITDM Alumni\n"
        "Rohan,Mehta,https://linkedin.com/in/rm,rohan@example.com,Razorpay,Engineering Manager,01 Sep 2026,Hackathon\n"
        "Priya,Nair,https://linkedin.com/in/pn,,Postman,Technical Recruiter,01 Aug 2026,\n"
    ).encode("utf-8")

    conns = parse_linkedin_connections_csv(sample)
    assert len(conns) == 3
    assert conns[0]["category"] == "CTO / Engineering Head"
    assert conns[0]["email"] is None
    assert conns[1]["category"] == "Engineering Manager"
    assert conns[1]["email"] == "rohan@example.com"
    assert conns[2]["category"] == "Technical Recruiter"

    cat, _, _ = categorize_connection("Software Engineer", "BrowserStack")
    assert cat == "Software Engineer"


def test_full_12_step_workflow_phases_3_to_6(client: TestClient):
    # 1. Seed synthetic demo profile (Aarav Sharma)
    res = client.post("/api/v1/resumes/seed-demo")
    assert res.status_code == 201
    resume = res.json()
    student_id = resume["student_id"]

    # 2. Run 12-step automation workflow (Discovery + Verification + Startups + Matching + Drafts)
    wf = client.post(
        "/api/v1/workflow/run",
        json={
            "resume_id": resume["id"],
            "cities": ["Bengaluru", "Hyderabad", "Pune", "Remote India"],
            "include_live_web": False,
            "generate_top_drafts": 2,
        },
    )
    assert wf.status_code == 200
    wjson = wf.json()
    assert wjson["jobs_discovered"] >= 8
    assert wjson["startups_indexed"] >= 5
    assert wjson["matches_computed"] >= 8
    assert wjson["top_match_score"] > 50
    assert wjson["drafts_pending_approval"] == 2

    # 3. Verify Phase 3 Match explanations & non-probability disclaimer
    matches = client.get("/api/v1/matches").json()
    assert len(matches) >= 8
    top = matches[0]
    assert "does not represent hiring probability" in top["disclaimer"].lower()
    assert top["weights_used"]["skills"] == pytest.approx(0.30, rel=1e-2)
    assert isinstance(top["match_reasons"], list) and len(top["match_reasons"]) >= 1
    # Synthetic CS candidate should rank AI/Backend higher than VLSI
    top_roles = [m["job"]["role_category"] for m in matches[:4]]
    assert "VLSI / Semiconductor Intern" not in top_roles

    # 4. Phase 4 Startups prioritized by Bengaluru/Hyderabad & skill overlap
    startups = client.get("/api/v1/startups").json()
    assert len(startups) >= 8
    assert startups[0]["skill_overlap_score"] > 0

    # 5. Phase 4 LinkedIn CSV Demo Import & Referral Ranking
    refs = client.post("/api/v1/referrals/seed-demo")
    assert refs.status_code == 200
    rjson = refs.json()
    assert len(rjson) == 5
    assert rjson[0]["relevance_score"] > 50

    # 6. Phase 5 Outreach Approval Gate (never auto-sent)
    drafts = client.get("/api/v1/outreach").json()
    assert len(drafts) == 2
    assert all(d["approval_status"] == "pending_review" for d in drafts)
    approved = client.post(f"/api/v1/outreach/{drafts[0]['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "approved"

    # 7. Phase 5 Application Tracker & Due Follow-Up Reminder
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    created_app = client.post(
        "/api/v1/applications",
        json={
            "student_id": student_id,
            "job_id": top["job_id"],
            "company_name": top["job"]["company_name"],
            "role_title": top["job"]["title"],
            "status": "Applied",
            "applied_date": date.today().isoformat(),
            "follow_up_date": tomorrow,
            "referral_status": "Requested",
        },
    )
    assert created_app.status_code == 201
    app_data = created_app.json()
    assert app_data["follow_up_due"] is True

    summary = client.get("/api/v1/applications/summary").json()
    assert summary["counts"]["Applied"] == 1
    assert len(summary["due_reminders"]) == 1

    # 8. Phase 6 Community Mode privacy & anonymous analytics
    post_anon = client.post(
        "/api/v1/community/posts",
        json={
            "student_id": student_id,
            "title": "AI Intern",
            "company_name": "Sarvam AI",
            "location": "Bengaluru",
            "application_url": "https://www.sarvam.ai/careers",
            "notes": "Verified on official careers page.",
        },
    )
    assert post_anon.status_code == 201
    assert "Anonymous" in post_anon.json()["author_alias"]

    # Opt into sharing profile & check analytics never leaks private email/resume
    client.patch(f"/api/v1/students/{student_id}/privacy", json={"opt_in_community_share": True})
    analytics = client.get("/api/v1/community/analytics").json()
    assert len(analytics["opted_in_shared_peers"]) == 1
    assert "email" not in analytics["opted_in_shared_peers"][0]
    assert "raw_text" not in analytics["opted_in_shared_peers"][0]


def test_sarvam_chat_provider_integration(monkeypatch):
    from app.core import config
    from app.core.llm import SarvamChatProvider, get_llm_provider

    monkeypatch.setattr(config.settings, "sarvam_api_key", "test_sarvam_key")
    monkeypatch.setattr(config.settings, "llm_provider", "sarvam")
    provider = get_llm_provider()
    assert isinstance(provider, SarvamChatProvider)
    assert provider.name == f"sarvam:{config.settings.sarvam_model}"

    class _FakeResp:
        status_code = 200

        @staticmethod
        def json():
            return {"choices": [{"message": {"content": "Hi Pratyush, reaching out from IIITDM Jabalpur."}}]}

    import requests

    def _fake_post(url, headers=None, json=None, timeout=15):
        assert url == config.settings.sarvam_api_url
        assert headers["api-subscription-key"] == "test_sarvam_key"
        return _FakeResp()

    monkeypatch.setattr(requests, "post", _fake_post)
    out = provider.complete("system", "user")
    assert out == "Hi Pratyush, reaching out from IIITDM Jabalpur."


def test_linkedin_zip_export_import_and_summary(client: TestClient):
    import io
    import zipfile
    from app.agents.referral_matching import normalize_company_key

    assert normalize_company_key("Samsung R&D Institute India - Bangalore") == "samsung"
    assert normalize_company_key("Intel Corporation") == "intel"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Profile.csv", "First Name,Last Name,Headline,Summary,Geo Location\nAarav,Sharma,Builder,Distributed systems & ML,Hyderabad\n")
        zf.writestr("Education.csv", "School Name,Start Date,End Date,Degree Name\nIndian Institute of Information Technology Design and Manufacturing Jabalpur,Aug 2024,Jul 2028,B.Tech\n")
        zf.writestr("Skills.csv", "Name\nPython\nMachine Learning\nREST APIs\n")
        zf.writestr("Connections.csv", "First Name,Last Name,URL,Email Address,Company,Position\nAnanya,Sharma,https://linkedin.com/in/as,,Razorpay,Engineering Manager\n")
        zf.writestr("Jobs/Saved Jobs.csv", "Saved Date,Job Url,Job Title,Company Name\n7/23/26,https://linkedin.com/jobs/1,Software Engineer Intern,Stripe\n")

    resp = client.post(
        "/api/v1/linkedin/import-zip",
        files={"file": ("export.zip", buf.getvalue(), "application/zip")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["full_name"] == "Aarav Sharma"
    assert data["graduation_year"] == 2028
    assert data["connections_imported"] == 1
    assert data["applications_imported"] == 1

    sum_resp = client.get("/api/v1/referrals/summary", params={"student_id": data["student_id"]})
    assert sum_resp.status_code == 200
    assert sum_resp.json()["total_connections"] == 1


def test_find_referrals_by_job_link(client: TestClient):
    from app.agents.referral_matching import extract_job_context_from_url

    ctx_gh = extract_job_context_from_url("https://boards.greenhouse.io/razorpay/jobs/12345")
    assert ctx_gh["company"] == "Razorpay"

    ctx_li = extract_job_context_from_url("https://www.linkedin.com/jobs/view/backend-intern-at-stripe-4454538326/")
    assert ctx_li["company"] == "Stripe"
    assert ctx_li["linkedin_job_id"] == "4454538326"

    client.post("/api/v1/resumes/seed-demo")
    client.post("/api/v1/referrals/seed-demo")

    resp = client.post(
        "/api/v1/referrals/find-by-link",
        json={"job_url": "https://boards.greenhouse.io/razorpay/jobs/999", "include_shared_network": True},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["resolved_company"] == "Razorpay"
    assert len(body["linkedin_search_links"]) == 4
    assert body["total_network_matches"] >= 1
    assert body["network_candidates"][0]["referral_likelihood"] >= 70


def test_external_application_logging_and_auto_reminder(client: TestClient):
    seed_res = client.post("/api/v1/resumes/seed-demo")
    student_id = seed_res.json()["student_id"]

    # Post an external Instahyre job URL without specifying company or follow_up_date
    created = client.post(
        "/api/v1/applications",
        json={
            "student_id": student_id,
            "application_url": "https://www.instahyre.com/job-5001-backend-intern-at-razorpay-bangalore/",
            "status": "Applied",
            "auto_remind_days": 5,
        },
    )
    assert created.status_code == 201
    app_data = created.json()
    assert app_data["company_name"] == "Razorpay"
    assert app_data["source_platform"] == "Instahyre"
    assert app_data["applied_date"] is not None
    assert app_data["follow_up_date"] is not None
    assert app_data["days_until_follow_up"] == 5
    assert len(app_data["history"]) == 1

    # Advance stage to Interviewing and verify timeline history appends cleanly
    upd = client.patch(
        f"/api/v1/applications/{app_data['id']}",
        json={"status": "Interviewing", "process_stage": "Technical Interview"},
    )
    assert upd.status_code == 200
    assert upd.json()["process_stage"] == "Technical Interview"
    assert len(upd.json()["history"]) == 2


def test_linkedin_url_normalization_and_no_scraping_boundary(client: TestClient, monkeypatch):
    from app.agents.referral_matching import normalize_linkedin_profile_url
    from app.agents.verification import VerificationAgent
    import requests

    # Missing scheme & blank URL normalize cleanly without broken links
    assert normalize_linkedin_profile_url("linkedin.com/in/test-user", "Test User", "Razorpay") == "https://linkedin.com/in/test-user"
    fallback = normalize_linkedin_profile_url("", "Ananya Verma", "Sarvam AI")
    assert fallback.startswith("https://www.linkedin.com/search/results/people/?keywords=")
    assert "Ananya" in fallback and "Sarvam" in fallback

    # Demo referral seed should never contain fake 404 /in/... placeholder slugs
    client.post("/api/v1/resumes/seed-demo")
    seeded = client.post("/api/v1/referrals/seed-demo")
    assert seeded.status_code == 200
    for item in seeded.json():
        assert item["connection"]["profile_url"].startswith("https://www.linkedin.com/search/results/people/")
        assert item["connection"]["search_url"].startswith("https://www.linkedin.com/search/results/people/")

    # VerificationAgent must never scrape linkedin.com via requests.get
    def _fail_get(*args, **kwargs):
        raise AssertionError("Automated HTTP scraping of linkedin.com should not occur")

    monkeypatch.setattr(requests, "get", _fail_get)
    res = VerificationAgent().run_with_retry(
        job_payload={
            "title": "Software Engineer Intern",
            "company_name": "Razorpay",
            "description_text": "Python backend internship",
            "application_url": "https://www.linkedin.com/jobs/view/123456/",
            "source_url": "https://www.linkedin.com/jobs/view/123456/",
            "source_platform": "linkedin",
        },
        check_live_url=True,
    )
    assert res.data["verification_status"] == "Listed"
    assert any("blocks automated HTTP checks" in n for n in res.data["verification_notes"])


def test_email_status_sync_classification_and_stage_progression(client: TestClient):
    seed_res = client.post("/api/v1/resumes/seed-demo")
    student_id = seed_res.json()["student_id"]

    st = client.get("/api/v1/applications/email-sync/status")
    assert st.status_code == 200
    assert st.json()["read_only"] is True

    # 1. Application confirmation email creates Applied record
    r1 = client.post(
        "/api/v1/applications/sync-email",
        json={
            "student_id": student_id,
            "mode": "parse_text",
            "sender": "Stripe Recruiting <no-reply@us.greenhouse-mail.io>",
            "subject": "Thank you for applying to Stripe - Software Engineer Intern",
            "body": "We have received your application for the role of Software Engineer Intern.",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["matched_updates"] == 1
    assert r1.json()["updates"][0]["company_name"] == "Stripe"
    assert r1.json()["updates"][0]["process_stage"] == "Applied"

    # 2. HackerRank assessment advances same Stripe application to Online Assessment
    r2 = client.post(
        "/api/v1/applications/sync-email",
        json={
            "student_id": student_id,
            "mode": "parse_text",
            "sender": "Stripe Assessment <support@hackerrank.com>",
            "subject": "HackerRank Online Assessment from Stripe",
            "body": "You are invited to complete the coding test for Software Engineer Intern.",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["updates"][0]["action"] == "updated"
    assert r2.json()["updates"][0]["process_stage"] == "Online Assessment"

    # 3. Interview invite advances stage to Technical Interview
    r3 = client.post(
        "/api/v1/applications/sync-email",
        json={
            "student_id": student_id,
            "mode": "parse_text",
            "sender": "recruiting@stripe.com",
            "subject": "Technical Interview invitation from Stripe",
            "body": "We would love to schedule an interview round via Zoom.",
        },
    )
    assert r3.status_code == 200
    assert r3.json()["updates"][0]["process_stage"] == "Technical Interview"


def test_edit_outreach_draft(client: TestClient):
    client.post("/api/v1/resumes/seed-demo")
    created = client.post(
        "/api/v1/outreach/draft",
        json={"channel": "founder_outreach", "recipient_name": "Pratyush", "recipient_company": "Sarvam AI"},
    )
    assert created.status_code == 201
    draft_id = created.json()["id"]

    edited = client.patch(
        f"/api/v1/outreach/{draft_id}",
        json={
            "recipient_name": "Pratyush Kumar",
            "subject": "B.Tech CSE '27 Backend & Agentic AI Intern — Sarvam AI",
            "body": "Hi Pratyush,\n\nI built an Agentic AI pipeline in Python & FastAPI and would love to contribute as an intern.",
        },
    )
    assert edited.status_code == 200
    edata = edited.json()
    assert edata["recipient_name"] == "Pratyush Kumar"
    assert edata["subject"] == "B.Tech CSE '27 Backend & Agentic AI Intern — Sarvam AI"
    assert "Agentic AI pipeline" in edata["body"]
    assert edata["approval_status"] == "pending_review"


def test_tailor_ats_resume_and_export(client: TestClient):
    res = client.post("/api/v1/resumes/seed-demo")
    resume_id = res.json()["id"]

    tailored = client.post(
        "/api/v1/resumes/tailor",
        json={
            "resume_id": resume_id,
            "company_name": "Sarvam AI",
            "job_title": "AI Engineer Intern",
            "job_description": "Build FastAPI inference APIs, LangChain AI agents, PostgreSQL vector pipelines, and Kubernetes deployments.",
        },
    )
    assert tailored.status_code == 200
    tdata = tailored.json()
    assert tdata["ats_score"] > 0
    assert "FastAPI" in tdata["matched_keywords"]
    assert "LangChain" in tdata["matched_keywords"]
    assert "Kubernetes" in tdata["missing_keywords"]
    assert "never fabricating skills" in tdata["disclaimer"].lower()
    assert "compute_device" in tdata

    exp_docx = client.post(
        "/api/v1/resumes/tailor/export",
        json={"format": "docx", "tailored_resume": tdata["tailored_resume"]},
    )
    assert exp_docx.status_code == 200
    assert exp_docx.content.startswith(b"PK")

    exp_pdf = client.post(
        "/api/v1/resumes/tailor/export",
        json={"format": "pdf", "tailored_resume": tdata["tailored_resume"]},
    )
    assert exp_pdf.status_code == 200
    assert exp_pdf.content.startswith(b"%PDF")


def test_freshly_funded_radar_filtering(monkeypatch):
    from app.agents.job_discovery import JobDiscoveryAgent
    from app.agents.verification import VerificationAgent

    sample_payload = {
        "jobs": [
            {
                "Company": "USOnlyAI",
                "Role/Title": "Founding Software Engineer",
                "Role Track": "Backend",
                "Stage": "Seed",
                "Batch / Round": "YC W26",
                "VC Backers": "YC",
                "Team Size": 12,
                "Founding Signal": "True Founding",
                "Salary / Equity": "$160k + 0.5%",
                "Location": "San Francisco, CA",
                "Work Mode": "On-site",
                "Geo Scope": "US Work Auth Only",
                "Posted Date": "2026-11-28",
                "Application Link": "https://jobs.ashbyhq.com/usonlyai/1",
                "is_founding_builder": True,
            },
            {
                "Company": "BharatGen Labs",
                "Role/Title": "Founding AI Engineer",
                "Role Track": "AI/ML",
                "Stage": "Seed",
                "Batch / Round": "YC S25",
                "VC Backers": "Peak XV",
                "Team Size": 18,
                "Founding Signal": "True Founding",
                "Salary / Equity": "₹18L–₹24L + 0.25%",
                "Location": "Bengaluru, India",
                "Work Mode": "Hybrid",
                "Geo Scope": "India / APAC",
                "Posted Date": "2026-11-29",
                "Application Link": "https://jobs.ashbyhq.com/bharatgen/founding-ai",
                "OSS Repo": "https://github.com/bharatgen/core",
                "is_founding_builder": True,
            },
            {
                "Company": "DeadLink Labs",
                "Role/Title": "Founding Backend Engineer",
                "Stage": "Seed",
                "Team Size": 8,
                "Location": "Bengaluru, India",
                "Work Mode": "Hybrid",
                "Geo Scope": "India / APAC",
                "Application Link": "https://jobs.ashbyhq.com/deadlink/1",
                "is_founding_builder": True,
            },
        ]
    }
    health_payload = {
        "urls": {
            "https://jobs.ashbyhq.com/deadlink": {"status": "broken", "code": 404},
        }
    }

    class DummyResp:
        def __init__(self, data):
            self.status_code = 200
            self._data = data

        def json(self):
            return self._data

    def fake_get(url, *a, **kw):
        if "link_health.json" in url:
            return DummyResp(health_payload)
        return DummyResp(sample_payload)

    monkeypatch.setattr("app.agents.job_discovery.requests.get", fake_get)
    agent = JobDiscoveryAgent()
    items = agent._fetch_freshly_funded_radar(max_items=10)
    assert len(items) == 1
    assert items[0]["company_name"] == "BharatGen Labs"
    assert items[0]["source_platform"] == "freshly_funded_radar"
    assert items[0]["stipend_text"] == "₹18L–₹24L + 0.25%"
    assert "OSS Repo: https://github.com/bharatgen/core" in items[0]["description_text"]
    ver = VerificationAgent()._execute(job_payload=items[0], check_live_url=False)
    assert ver.status == "success"
    assert ver.data["verification_status"] in ("Verified", "Listed")


def test_agent_manifest_llms_txt_and_agent_run(client):
    llms = client.get("/llms.txt")
    assert llms.status_code == 200
    assert "/api/v1/agent/run" in llms.text

    manifest = client.get("/api/v1/agent/manifest")
    assert manifest.status_code == 200
    mdata = manifest.json()
    assert mdata["name"] == "CampusHire AI"
    assert any(t["name"] == "agent_run" for t in mdata["tools"])

    run_resp = client.post(
        "/api/v1/agent/run",
        json={
            "resume_text": (
                "Aarav Sharma | IIITDM Jabalpur B.Tech CSE 2027 | CGPA 8.4 | "
                "Skills: Python, FastAPI, React, TypeScript, Docker, PostgreSQL, LangChain. "
                "Projects: Built CampusHire AI inference API reducing latency by 35% across 1000+ queries."
            ),
            "company_name": "Sarvam AI",
            "job_title": "AI Engineer Intern",
            "job_description": "Build FastAPI inference APIs, LangChain agents, and PostgreSQL pipelines.",
            "top_k": 3,
            "include_tailored_resume": True,
            "include_outreach_draft": True,
        },
    )
    assert run_resp.status_code == 200
    rdata = run_resp.json()
    assert rdata["status"] == "ok"
    assert rdata["tailored_ats_resume"] is not None
    assert rdata["tailored_ats_resume"]["ats_score"] > 0
    assert rdata["outreach_draft"] is not None
    assert rdata["outreach_draft"]["approval_status"] == "pending_review"


def test_empty_database_url_falls_back_to_sqlite(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("DATABASE_URL", "")
    s = Settings()
    assert s.database_url.startswith("sqlite:///")


def test_privacy_vault_encryption_zero_training_and_interview_prep(client):
    # Seed synthetic demo resume -> encrypted at rest via Fernet
    seed = client.post("/api/v1/resumes/seed-demo")
    assert seed.status_code in (200, 201)
    rid = seed.json()["id"]

    status_resp = client.get("/api/v1/privacy/status")
    assert status_resp.status_code == 200
    sdata = status_resp.json()
    assert sdata["encryption_at_rest"]["enabled"] is True
    assert sdata["ai_training_policy"]["no_ai_training"] is True
    assert sdata["encryption_at_rest"]["resumes_encrypted"] >= 1
    assert sdata["encryption_at_rest"]["all_resumes_encrypted"] is True

    exp_resp = client.get("/api/v1/privacy/export-vault")
    assert exp_resp.status_code == 200
    assert len(exp_resp.json()["resumes"]) >= 1

    prep_resp = client.post(
        "/api/v1/interview/prep",
        json={
            "resume_id": rid,
            "company_name": "Sarvam AI",
            "job_title": "Founding AI Engineer Intern",
            "job_description": "Build FastAPI LLM agents and Docker pipelines at Seed stage.",
        },
    )
    assert prep_resp.status_code == 200
    pdata = prep_resp.json()
    assert len(pdata["project_defense_questions"]) >= 1
    assert len(pdata["round_breakdown"]) >= 1
    assert "never retained for model training" in pdata["zero_training_notice"].lower()
