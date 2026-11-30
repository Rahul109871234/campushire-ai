"""ResumeTailorAgent: Deep-context ATS resume tailoring with optional NVIDIA CUDA acceleration."""
from __future__ import annotations

import io
import json
import re
from typing import Any, Dict, List, Optional

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.agents.base import BaseAgent
from app.agents.resume_parser import (
    DOMAINS_AND_CONCEPTS,
    FRAMEWORKS_AND_TOOLS,
    PROGRAMMING_LANGUAGES,
    _extract_matches,
)
from app.core.llm import cosine_similarity, get_embedding_provider, get_llm_provider
from app.core.logging import structured_log
from app.schemas.contracts import AgentResult


def detect_compute_device() -> Dict[str, Any]:
    """Detect NVIDIA CUDA GPU if PyTorch+CUDA is installed, else report CPU / Cloud LLM."""
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            gpu_name = torch.cuda.get_device_name(0)
            return {
                "device": "cuda",
                "nvidia_gpu_active": True,
                "label": f"NVIDIA GPU ({gpu_name})",
            }
    except Exception:
        pass

    llm = get_llm_provider()
    return {
        "device": "cpu",
        "nvidia_gpu_active": False,
        "label": f"Local CPU + {llm.name} Cloud GPU" if llm else "Local CPU (Deterministic NLP)",
    }


def _extract_jd_keywords(job_title: str, job_description: str, required_skills: Optional[List[str]] = None) -> List[str]:
    combined = f"{job_title}\n{job_description}\n{' '.join(required_skills or [])}"
    vocab = PROGRAMMING_LANGUAGES + FRAMEWORKS_AND_TOOLS + DOMAINS_AND_CONCEPTS
    found = set(_extract_matches(combined, vocab))
    for rs in (required_skills or []):
        if rs and len(rs.strip()) >= 2:
            found.add(rs.strip())
    return sorted(found, key=lambda s: s.lower())


def _safe_parse_json_obj(raw: str) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


class ResumeTailorAgent(BaseAgent):
    """Tailors a student's verified resume to a specific JD for maximum ATS parseability."""

    agent_name = "ResumeTailorAgent"

    def _execute(
        self,
        profile: Dict[str, Any],
        raw_text: str,
        job_title: str,
        company_name: str,
        job_description: str,
        required_skills: Optional[List[str]] = None,
    ) -> AgentResult:
        compute = detect_compute_device()
        logs = [
            structured_log(
                "resume_tailor_started",
                company=company_name,
                job_title=job_title,
                compute_device=compute["label"],
            )
        ]

        jd_keywords = _extract_jd_keywords(job_title, job_description, required_skills)
        candidate_skills = (
            (profile.get("programming_languages") or [])
            + (profile.get("frameworks_and_tools") or [])
            + (profile.get("domains_and_concepts") or [])
        )
        cand_lower = {s.lower() for s in candidate_skills}
        raw_lower = (raw_text or "").lower()

        matched_kw = [kw for kw in jd_keywords if kw.lower() in cand_lower or kw.lower() in raw_lower]
        missing_kw = [kw for kw in jd_keywords if kw not in matched_kw]

        keyword_match_pct = round((len(matched_kw) / max(len(jd_keywords), 1)) * 100.0, 1) if jd_keywords else 75.0

        embedder = get_embedding_provider()
        jd_vec = embedder.embed(f"{job_title} at {company_name}. {job_description[:1800]} {' '.join(jd_keywords)}")
        resume_vec = embedder.embed(f"{' '.join(candidate_skills)} {raw_text[:2200]}")
        semantic_pct = round(max(0.0, min(1.0, cosine_similarity(resume_vec, jd_vec))) * 100.0, 1)

        # Rank projects by semantic alignment to this exact JD and structure into XYZ/KPI bullets
        kpi_re = re.compile(
            r"\b\d+(?:\.\d+)?(?:\s*(?:%|ms|sec|s|x|k|m|req/s|rps|qps|users|queries|endpoints|gb|mb|tb|\+))\b",
            re.I,
        )
        projects = profile.get("projects") or []
        ranked_projects: List[Dict[str, Any]] = []
        for idx, proj in enumerate(projects):
            p_title = proj.get("title") or f"Project {idx + 1}"
            p_desc = (proj.get("description") or "").strip()
            p_tech = proj.get("technologies") or []
            p_vec = embedder.embed(f"{p_title} {p_desc} {' '.join(p_tech)}")
            rel = round(max(0.0, min(1.0, cosine_similarity(p_vec, jd_vec))) * 100.0, 1)

            extracted_kpis = list(dict.fromkeys(m.group(0).strip() for m in kpi_re.finditer(p_desc)))
            sentences = [s.strip().rstrip(".") for s in re.split(r"[.;]\s+|\n+", p_desc) if len(s.strip()) >= 12]
            tech_str = ", ".join(p_tech[:6])
            bullets: List[str] = []
            if sentences:
                first = sentences[0]
                if tech_str and not any(t.lower() in first.lower() for t in p_tech[:2]):
                    bullets.append(f"Engineered {p_title} using {tech_str} to {first[0].lower() + first[1:] if len(first) > 1 else first}.")
                else:
                    bullets.append(f"{first}.")
                for extra in sentences[1:3]:
                    bullets.append(f"{extra}.")
            elif p_desc:
                bullets.append(p_desc)
            if len(bullets) == 1 and tech_str:
                bullets.append(f"Architected and integrated core workflow with {tech_str} aligned with production reliability.")

            ranked_projects.append(
                {
                    "title": p_title,
                    "description": p_desc,
                    "technologies": p_tech,
                    "relevance_score": rel,
                    "bullets": bullets[:3],
                    "extracted_kpis": extracted_kpis,
                    "has_verified_kpi": len(extracted_kpis) > 0,
                    "kpi_prompt": None if extracted_kpis else "Add a real performance KPI from your project (e.g., latency in ms, % speedup, accuracy %, or users served).",
                }
            )
        ranked_projects.sort(key=lambda x: -x["relevance_score"])

        # ATS structural completeness check
        has_sections = sum(
            [
                bool(profile.get("full_name")),
                bool(profile.get("institution")),
                len(candidate_skills) >= 3,
                len(projects) >= 1,
                bool(profile.get("certifications") or profile.get("achievements")),
            ]
        )
        format_pct = round((has_sections / 5.0) * 100.0, 1)
        ats_score = round(keyword_match_pct * 0.50 + semantic_pct * 0.35 + format_pct * 0.15, 1)

        # Prioritize skills so matched JD keywords appear first within standard ATS categories
        matched_set = {k.lower() for k in matched_kw}
        prioritized_skills = {
            "Languages": sorted(
                profile.get("programming_languages") or [],
                key=lambda s: (0 if s.lower() in matched_set else 1, s),
            ),
            "Frameworks, Databases & Tools": sorted(
                profile.get("frameworks_and_tools") or [],
                key=lambda s: (0 if s.lower() in matched_set else 1, s),
            ),
            "Domains & Core CS": sorted(
                profile.get("domains_and_concepts") or [],
                key=lambda s: (0 if s.lower() in matched_set else 1, s),
            ),
        }

        full_name = profile.get("full_name") or "Candidate"
        college = profile.get("institution") or "PDPM IIITDM Jabalpur"
        degree = profile.get("degree") or "B.Tech"
        branch = profile.get("branch") or "Engineering"
        grad_year = profile.get("graduation_year")
        grad_str = f"Class of {grad_year}" if grad_year else ""
        top_stack = ", ".join((matched_kw or candidate_skills)[:6]) or "software engineering"

        tailored_summary = (
            f"{degree} {branch} undergraduate at {college} ({grad_str or 'Undergraduate'}) targeting the {job_title} role at {company_name}. "
            f"Hands-on experience building with {top_stack}."
        )

        # Deep-context LLM tailoring (Sarvam AI) strictly grounded in verified profile JSON
        llm_used = "deterministic"
        llm = get_llm_provider()
        if llm is not None:
            sys_prompt = (
                "You are an expert technical ATS resume editor using Jake's Resume + Google X-Y-Z Impact format. "
                "Rewrite each project into 2-3 high-impact engineering bullets following: "
                "[Strong Action Verb] + [What was built/solved] + [How it was achieved: architecture, stack, algorithm] + [Verified KPI/performance metric if present]. "
                "Keep bullets 16-32 words, crisp, and ATS-keyword aligned. "
                "STRICT GROUNDING RULE: Use ONLY skills, technologies, college, degree, graduation year, metrics, and project facts "
                "explicitly present in the Candidate JSON. NEVER invent percentages, latencies, employers, GPAs, or missing skills. "
                "Return ONLY valid JSON: {\"summary\": \"...\", \"projects\": [{\"title\": \"...\", \"bullets\": [\"...\", \"...\"]}]}."
            )
            user_prompt = (
                f"Target Role: {job_title} at {company_name}\n"
                f"Target JD Keywords: {', '.join(jd_keywords[:18])}\n"
                f"JD Excerpt: {job_description[:1400]}\n\n"
                f"Candidate JSON:\n"
                f"Name={full_name}, College={college}, Degree={degree}, Branch={branch}, GradYear={grad_year}\n"
                f"Verified Skills={', '.join(candidate_skills)}\n"
                f"Projects={json.dumps(ranked_projects[:4])}"
            )
            raw_llm = llm.complete(sys_prompt, user_prompt, max_tokens=900, temperature=0.25)
            parsed_llm = _safe_parse_json_obj(raw_llm or "")
            if parsed_llm:
                if isinstance(parsed_llm.get("summary"), str) and len(parsed_llm["summary"].strip()) >= 25:
                    tailored_summary = parsed_llm["summary"].strip()
                llm_projs = parsed_llm.get("projects")
                if isinstance(llm_projs, list):
                    by_title = {str(p.get("title", "")).strip().lower(): p for p in llm_projs if isinstance(p, dict)}
                    for rp in ranked_projects:
                        match_p = by_title.get(rp["title"].strip().lower())
                        if match_p and isinstance(match_p.get("bullets"), list) and match_p["bullets"]:
                            rp["bullets"] = [str(b).strip() for b in match_p["bullets"] if str(b).strip()][:3]
                llm_used = llm.name

        recommendations = [
            "Use single-column ATS layout (no tables, multi-column text boxes, or icons) when uploading to Workday/Greenhouse.",
        ]
        if ranked_projects:
            recommendations.append(f"Lead with '{ranked_projects[0]['title']}' ({ranked_projects[0]['relevance_score']}% semantic JD alignment).")
        if missing_kw:
            recommendations.append(
                f"Skill gaps detected in JD ({', '.join(missing_kw[:6])}): learn/build with these before adding them—never fabricate unverified skills."
            )
        if not compute["nvidia_gpu_active"]:
            recommendations.append(
                "To enable local NVIDIA GPU tensor embeddings, install PyTorch with CUDA (`pip install torch sentence-transformers`) on a CUDA-capable host."
            )

        tailored_resume = {
            "full_name": full_name,
            "header_line": " | ".join(
                x
                for x in [
                    college,
                    f"{degree} {branch}".strip(),
                    grad_str,
                    profile.get("email"),
                    profile.get("phone"),
                    profile.get("github_url"),
                    profile.get("linkedin_url"),
                ]
                if x
            ),
            "tailored_summary": tailored_summary,
            "education": f"{college} — {degree} in {branch}" + (f" ({grad_str})" if grad_str else "") + (f" | CGPA: {profile['cgpa']}" if profile.get("cgpa") else ""),
            "prioritized_skills": prioritized_skills,
            "tailored_projects": ranked_projects,
            "certifications": profile.get("certifications") or [],
            "achievements": profile.get("achievements") or [],
        }

        plain_lines = [
            full_name.upper(),
            tailored_resume["header_line"],
            "",
            "EDUCATION",
            tailored_resume["education"],
            "",
            "SUMMARY",
            tailored_summary,
            "",
            "EXPERIENCE & PROJECTS",
        ]
        for rp in ranked_projects:
            plain_lines.append(f"{rp['title']} | {', '.join(rp['technologies'])}" if rp["technologies"] else rp["title"])
            for b in rp["bullets"]:
                plain_lines.append(f"• {b}")
        plain_lines += ["", "TECHNICAL SKILLS"]
        for grp, vals in prioritized_skills.items():
            if vals:
                plain_lines.append(f"{grp}: {', '.join(vals)}")
        if tailored_resume["certifications"] or tailored_resume["achievements"]:
            plain_lines += ["", "CERTIFICATIONS & ACHIEVEMENTS"]
            for item in tailored_resume["certifications"] + tailored_resume["achievements"]:
                plain_lines.append(f"• {item}")

        tailored_resume["ats_plain_text"] = "\n".join(plain_lines)

        logs.append(structured_log("resume_tailor_completed", ats_score=ats_score, llm=llm_used, compute=compute["label"]))
        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={
                "target_company": company_name,
                "target_role": job_title,
                "compute_device": compute,
                "llm_provider": llm_used,
                "ats_score": ats_score,
                "keyword_match_score": keyword_match_pct,
                "semantic_alignment_score": semantic_pct,
                "ats_format_score": format_pct,
                "matched_keywords": matched_kw,
                "missing_keywords": missing_kw,
                "ats_recommendations": recommendations,
                "tailored_resume": tailored_resume,
                "disclaimer": "ATS compatibility score reflects verified keyword and semantic alignment only—never fabricating skills or implying hiring probability.",
            },
            logs=logs,
        )


def _add_bottom_border(paragraph) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "1E293B")
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def build_tailored_ats_docx_bytes(tailored_resume: Dict[str, Any]) -> bytes:
    """Render a Jake's Resume style single-column, zero-table ATS-compatible DOCX."""
    doc = docx.Document()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10)

    for sec in doc.sections:
        sec.top_margin = Inches(0.5)
        sec.bottom_margin = Inches(0.5)
        sec.left_margin = Inches(0.55)
        sec.right_margin = Inches(0.55)

    name_p = doc.add_paragraph()
    name_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name_p.paragraph_format.space_after = Pt(2)
    r = name_p.add_run((tailored_resume.get("full_name") or "Candidate").upper())
    r.bold = True
    r.font.size = Pt(16)
    r.font.color.rgb = RGBColor(15, 23, 42)

    hdr = doc.add_paragraph(tailored_resume.get("header_line") or "")
    hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hdr.paragraph_format.space_after = Pt(6)
    if hdr.runs:
        hdr.runs[0].font.size = Pt(9.5)

    def _add_section(title: str) -> None:
        h = doc.add_paragraph()
        run = h.add_run(title.upper())
        run.bold = True
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(15, 23, 42)
        h.paragraph_format.space_before = Pt(6)
        h.paragraph_format.space_after = Pt(3)
        _add_bottom_border(h)

    _add_section("Education")
    ed_p = doc.add_paragraph(tailored_resume.get("education") or "")
    ed_p.paragraph_format.space_after = Pt(3)

    _add_section("Summary")
    sum_p = doc.add_paragraph(tailored_resume.get("tailored_summary") or "")
    sum_p.paragraph_format.space_after = Pt(3)

    _add_section("Experience & Projects")
    for rp in tailored_resume.get("tailored_projects") or []:
        pt = doc.add_paragraph()
        pt.paragraph_format.space_before = Pt(2)
        pt.paragraph_format.space_after = Pt(1)
        tr = pt.add_run(rp.get("title") or "Project")
        tr.bold = True
        tr.font.size = Pt(10.5)
        if rp.get("technologies"):
            tech_r = pt.add_run(f"  |  {', '.join(rp['technologies'])}")
            tech_r.italic = True
            tech_r.font.size = Pt(9.5)
        for b in rp.get("bullets") or []:
            bp = doc.add_paragraph(f"• {b}")
            bp.paragraph_format.left_indent = Inches(0.18)
            bp.paragraph_format.space_after = Pt(1.5)

    _add_section("Technical Skills")
    for grp, vals in (tailored_resume.get("prioritized_skills") or {}).items():
        if vals:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            r1 = p.add_run(f"{grp}: ")
            r1.bold = True
            p.add_run(", ".join(vals))

    certs = (tailored_resume.get("certifications") or []) + (tailored_resume.get("achievements") or [])
    if certs:
        _add_section("Certifications & Achievements")
        for c in certs:
            cp = doc.add_paragraph(f"• {c}")
            cp.paragraph_format.left_indent = Inches(0.18)
            cp.paragraph_format.space_after = Pt(1.5)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_tailored_ats_pdf_bytes(tailored_resume: Dict[str, Any]) -> bytes:
    """Render a Jake's Resume style single-column selectable-text ATS-compatible PDF."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    width, height = LETTER
    y = height - 42
    left = 42
    right = width - 42
    max_chars = 98

    def _ensure_space(need: int = 16) -> None:
        nonlocal y
        if y < 42 + need:
            c.showPage()
            y = height - 42

    def _draw_wrapped(text: str, font: str = "Helvetica", size: int = 9.5, step: int = 12, x_pos: int = left) -> None:
        nonlocal y
        words = (text or "").split()
        if not words:
            y -= step // 2
            return
        line = ""
        limit = max_chars - (3 if x_pos > left else 0)
        for w in words:
            cand = f"{line} {w}".strip()
            if len(cand) > limit:
                _ensure_space(step)
                c.setFont(font, size)
                c.drawString(x_pos, y, line)
                y -= step
                line = w
            else:
                line = cand
        if line:
            _ensure_space(step)
            c.setFont(font, size)
            c.drawString(x_pos, y, line)
            y -= step

    def _draw_section(title: str) -> None:
        nonlocal y
        y -= 4
        _ensure_space(22)
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(left, y, title.upper())
        y -= 3
        c.setLineWidth(0.7)
        c.line(left, y, right, y)
        y -= 12

    # Centered Header (Jake's Resume standard)
    full_name = (tailored_resume.get("full_name") or "Candidate").upper()
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width / 2.0, y, full_name)
    y -= 14
    header_line = tailored_resume.get("header_line") or ""
    if header_line:
        c.setFont("Helvetica", 8.5)
        c.drawCentredString(width / 2.0, y, header_line[:115])
        y -= 12

    _draw_section("Education")
    _draw_wrapped(tailored_resume.get("education") or "", font="Helvetica", size=9.5, step=12)

    _draw_section("Summary")
    _draw_wrapped(tailored_resume.get("tailored_summary") or "", font="Helvetica", size=9.5, step=12)

    _draw_section("Experience & Projects")
    for rp in tailored_resume.get("tailored_projects") or []:
        _ensure_space(18)
        title_txt = rp.get("title") or "Project"
        techs = ", ".join(rp.get("technologies") or [])
        c.setFont("Helvetica-Bold", 10)
        c.drawString(left, y, f"{title_txt}" + (f"  |  {techs}" if techs else "")[:92])
        y -= 12
        for b in rp.get("bullets") or []:
            _draw_wrapped(f"• {b}", font="Helvetica", size=9.2, step=11.5, x_pos=left + 10)
        y -= 2

    _draw_section("Technical Skills")
    for grp, vals in (tailored_resume.get("prioritized_skills") or {}).items():
        if vals:
            _draw_wrapped(f"{grp}: {', '.join(vals)}", font="Helvetica", size=9.3, step=11.5)

    certs = (tailored_resume.get("certifications") or []) + (tailored_resume.get("achievements") or [])
    if certs:
        _draw_section("Certifications & Achievements")
        for cert in certs:
            _draw_wrapped(f"• {cert}", font="Helvetica", size=9.2, step=11.5, x_pos=left + 10)

    c.save()
    return buf.getvalue()
