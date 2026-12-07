"""Synthetic demo profile generator (fictional candidate Aarav Sharma for testing/eval).

Strictly fictional sample fixture — never uses real student PII or real CVs.
"""
from __future__ import annotations

import io
from pathlib import Path
import docx
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.core.config import DATA_DIR

DEMO_STUDENT_RESUME_TEXT = """Aarav Sharma
aarav.demo@example.edu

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
- Agentic AI & NLP Pipeline: Built multi-step LLM agent workflows using Python, FastAPI, LangChain, and PostgreSQL reducing retrieval latency by 35% across 1000+ test queries.
- Concurrent Distributed Systems Engine: Implemented low-latency client-server communication using C++, TCP Sockets, POSIX Threads, and Redis caching handling 400 req/s cleanly.
- Full Stack Web Application Platform: Developed responsive React interfaces backed by Node.js, Express, MongoDB, and MySQL APIs.

ACHIEVEMENTS
- Active Competitive Programmer applying algorithms and data structures in C++ and Python.

PREFERENCES
Preferred Locations: Bengaluru, Hyderabad, Pune, Remote India
Target Roles: Software Development Engineer Intern, Backend Developer Intern, Full Stack Developer Intern, Data Scientist Intern, Machine Learning Intern, AI Engineer Intern, Generative AI / Agentic AI Intern
"""


def build_demo_student_docx_bytes() -> bytes:
    document = docx.Document()
    for line in DEMO_STUDENT_RESUME_TEXT.strip().splitlines():
        if line in {"EDUCATION", "TECHNICAL SKILLS", "KEY PROJECTS", "ACHIEVEMENTS", "PREFERENCES"}:
            document.add_heading(line, level=2)
        elif line == "Aarav Sharma":
            document.add_heading(line, level=1)
        elif line.strip():
            document.add_paragraph(line)
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def build_demo_student_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=LETTER)
    y = 750
    for line in DEMO_STUDENT_RESUME_TEXT.strip().splitlines():
        if not line.strip():
            y -= 8
            continue
        if line == "Aarav Sharma":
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
    pdf_path = DATA_DIR / "sample_demo_resume.pdf"
    docx_path = DATA_DIR / "sample_demo_resume.docx"
    pdf_path.write_bytes(build_demo_student_pdf_bytes())
    docx_path.write_bytes(build_demo_student_docx_bytes())
    return pdf_path, docx_path
