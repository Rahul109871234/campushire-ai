"""CampusHire AI FastAPI Application Entrypoint (All 6 Phases)."""
from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from app.agents.orchestrator import CentralOrchestrator
from app.api.routes import router
from app.core.config import settings
from app.core.database import SessionLocal, init_db


async def _radar_auto_sync_loop() -> None:
    """Background 6-hour sync for Freshly-Funded Radar & live startup boards."""
    cities = ["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Remote India"]
    while True:
        await asyncio.sleep(6 * 3600)
        if not settings.discovery_enable_live_web:
            continue
        def _run_sync() -> None:
            db = SessionLocal()
            try:
                orch = CentralOrchestrator(db)
                orch.discover_startups(include_live_web=True)
                orch.discover_and_verify_jobs(cities=cities, include_live_web=True)
            finally:
                db.close()

        try:
            await asyncio.to_thread(_run_sync)
        except Exception:
            pass


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    sync_task = None
    if settings.discovery_enable_live_web and not os.getenv("PYTEST_CURRENT_TEST"):
        sync_task = asyncio.create_task(_radar_auto_sync_loop())
    try:
        yield
    finally:
        if sync_task:
            sync_task.cancel()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Autonomous Internship & Job Discovery Platform for PDPM IIITDM Jabalpur (Phases 1–6).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)

app.include_router(router, prefix=settings.api_prefix)


@app.get("/llms.txt", response_class=PlainTextResponse, include_in_schema=False)
def llms_txt() -> str:
    """Standard AI-agent / LLM integration guide for CampusHire AI."""
    return """# CampusHire AI — Agent-Ready REST API

> Autonomous Internship, Startup & Job Discovery, Verification, Referral Matching, Jake's-Resume ATS Tailoring & Application Tracking API.

## Base URL & Discovery
- OpenAPI 3.1 Spec: /openapi.json
- Swagger UI: /docs
- Agent Tool Manifest: /api/v1/agent/manifest
- Health Check: GET /api/v1/health
- Auth: Bearer JWT access token (`POST /api/v1/auth/register` with DPDP consent or `POST /api/v1/auth/login`) + optional `X-API-Key` header for scoped automation

## One-Call Agent Pipeline
- POST /api/v1/agent/run
  Send `resume_id` (or raw `resume_text`) + optional `job_url` / `company_name` / `job_title` / `job_description`.
  Returns top matched verified jobs, warm referral contacts, Jake's-Resume X-Y-Z tailored ATS output, and an un-sent outreach draft.

## Modular Endpoints
- POST /api/v1/resumes/upload (multipart PDF/DOCX)
- POST /api/v1/jobs/discover
- POST /api/v1/matches/compute
- POST /api/v1/resumes/tailor
- POST /api/v1/resumes/tailor/export (format: docx | pdf)
- POST /api/v1/referrals/find-by-link
- POST /api/v1/outreach/generate
- POST /api/v1/applications
"""
