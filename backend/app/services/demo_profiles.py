"""Demo profile generator for Bandari Shaurya (PDPM IIITDM Jabalpur, Class of 2027).

Uses ONLY the verified facts supplied in the project specification without fabricating
GPAs, emails, dates, or unrelated coursework.
"""
from __future__ import annotations

import io
from pathlib import Path
import docx
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.core.config import DATA_DIR

BANDARI_SHAURYA_RESUME_TEXT = """Bandari Shaurya

EDUCATION
PDPM IIITDM Jabalpur
B.Tech in Computer Science and Engineering (CSE) | Graduating in 2027

TECHNICAL SKILLS
Programming Languages: Python, Java, C++
Frameworks & Backend Tools: React, Node.js, Express, FastAPI, Flask
Databases & Caching: PostgreSQL, MySQL, MongoDB, Redis
AI & Machine Learning: Machine Learning, NLP, LangChain, AI Agents
Systems & Core CS: Distributed Systems, TCP Sockets, POSIX Threads, Competitive Programming

KEY PROJECTS
- Agentic AI & NLP Pipeline: Built multi-step LLM agent workflows using Python, FastAPI, LangChain, and PostgreSQL for semantic document intelligence.
- Concurrent Distributed Systems Engine: Implemented low-latency client-server communication using C++, TCP Sockets, POSIX Threads, and Redis caching.
- Full Stack Web Application Platform: Developed responsive React interfaces backed by Node.js, Express, MongoDB, and MySQL APIs.

ACHIEVEMENTS
- Active Competitive Programmer applying algorithms and data structures in C++ and Python.

PREFERENCES
Preferred Locations: Bengaluru, Hyderabad, Pune, Remote India
Target Roles: Software Development Engineer Intern, Backend Developer Intern, Full Stack Developer Intern, Data Scientist Intern, Machine Learning Intern, AI Engineer Intern, Generative AI / Agentic AI Intern
"""


def build_bandari_shaurya_docx_bytes() -> bytes:
    document = docx.Document()
    for line in BANDARI_SHAURYA_RESUME_TEXT.strip().splitlines():
        if line in {"EDUCATION", "TECHNICAL SKILLS", "KEY PROJECTS", "ACHIEVEMENTS", "PREFERENCES"}:
            document.add_heading(line, level=2)
        elif line == "Bandari Shaurya":
            document.add_heading(line, level=1)
        elif line.strip():
            document.add_paragraph(line)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def build_bandari_shaurya_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    y = 750
    for line in BANDARI_SHAURYA_RESUME_TEXT.strip().splitlines():
        if not line.strip():
            y -= 8
            continue
        if line == "Bandari Shaurya":
            c.setFont("Helvetica-Bold", 16)
        elif line in {"EDUCATION", "TECHNICAL SKILLS", "KEY PROJECTS", "ACHIEVEMENTS", "PREFERENCES"}:
            c.setFont("Helvetica-Bold", 11)
        else:
            c.setFont("Helvetica", 9.5)
        c.drawString(45, y, line[:105])
        y -= 15
        if y < 50:
            c.showPage()
            y = 750
    c.save()
    return buf.getvalue()


def ensure_sample_resumes_on_disk() -> tuple[Path, Path]:
    pdf_path = DATA_DIR / "bandari_shaurya_resume.pdf"
    docx_path = DATA_DIR / "bandari_shaurya_resume.docx"
    pdf_path.write_bytes(build_bandari_shaurya_pdf_bytes())
    docx_path.write_bytes(build_bandari_shaurya_docx_bytes())
    return pdf_path, docx_path
