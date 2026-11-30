"""Curated & public seed opportunity registry for Indian tech hubs (Phase 2)."""
from __future__ import annotations

from typing import Any, Dict, List

# Sample verified/listed internship dataset across Bengaluru, Hyderabad, Pune, Mumbai, Delhi NCR & Remote India.
# Note: Missing stipends or deadlines are explicitly kept as None (never fabricated).
CURATED_INDIA_INTERNSHIPS: List[Dict[str, Any]] = [
    {
        "title": "Software Development Engineer Intern (Backend & Distributed Systems)",
        "company_name": "Razorpay",
        "company_domain": "razorpay.com",
        "location": "Bengaluru",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech / B.E. CSE or IT students graduating in 2027 or 2026.",
        "description_text": (
            "Work with core payments engineering teams in Bengaluru building low-latency backend APIs "
            "using Python, Java, Go, PostgreSQL, Redis, and distributed systems."
        ),
        "application_deadline": None,
        "application_url": "https://razorpay.com/jobs/",
        "source_url": "https://razorpay.com/jobs/",
        "source_platform": "company_careers",
    },
    {
        "title": "AI / Agentic AI Engineering Intern",
        "company_name": "Sarvam AI",
        "company_domain": "sarvam.ai",
        "location": "Bengaluru",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "3-6 months",
        "stipend_text": None,
        "eligibility_criteria": "Final or pre-final year B.Tech/M.Tech students (2026/2027 batch) with strong Python, NLP, and LLM agent projects.",
        "description_text": (
            "Build production agentic workflows, retrieval pipelines, and FastAPI inference services "
            "using Python, LangChain, PyTorch, NLP, and PostgreSQL."
        ),
        "application_deadline": None,
        "application_url": "https://www.sarvam.ai/careers",
        "source_url": "https://www.sarvam.ai/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "Machine Learning & Data Science Intern",
        "company_name": "Krutrim",
        "company_domain": "olakrutrim.com",
        "location": "Bengaluru",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "Undergraduate or graduate students in CS/AI graduating 2026 or 2027.",
        "description_text": (
            "Develop ML training evaluation pipelines, NLP benchmarks, and Python/FastAPI data tooling."
        ),
        "application_deadline": None,
        "application_url": "https://www.olakrutrim.com",
        "source_url": "https://www.olakrutrim.com",
        "source_platform": "company_careers",
    },
    {
        "title": "Backend Developer Intern (Python / FastAPI / Redis)",
        "company_name": "Darwinbox",
        "company_domain": "darwinbox.com",
        "location": "Hyderabad",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech CSE/ECE 2026/2027 batch with strong data structures, SQL/NoSQL, and backend API knowledge.",
        "description_text": (
            "Build scalable microservices and event-driven APIs in Hyderabad using Python, FastAPI, Node.js, "
            "MongoDB, MySQL, and Redis."
        ),
        "application_deadline": None,
        "application_url": "https://darwinbox.com/careers",
        "source_url": "https://darwinbox.com/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "Generative AI & NLP Research Intern",
        "company_name": "IIIT-H / T-Hub AI Startup Cohort",
        "company_domain": "t-hub.co",
        "location": "Hyderabad",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "3 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech 2nd/3rd year students (2027 batch welcome) passionate about Generative AI and NLP.",
        "description_text": (
            "Collaborate with deep-tech startups incubated at T-Hub Hyderabad on multi-agent AI workflows, "
            "LangChain orchestration, FastAPI backends, and RAG evaluation."
        ),
        "application_deadline": None,
        "application_url": "https://t-hub.co/programs/",
        "source_url": "https://t-hub.co/programs/",
        "source_platform": "t_hub",
    },
    {
        "title": "Full Stack Developer Intern (React + Node.js)",
        "company_name": "BrowserStack",
        "company_domain": "browserstack.com",
        "location": "Mumbai",
        "is_remote_india": True,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech/B.E. CS students graduating in 2026 or 2027.",
        "description_text": (
            "Contribute to developer testing infrastructure dashboards using React, TypeScript, Node.js, "
            "Express, PostgreSQL, and Redis."
        ),
        "application_deadline": None,
        "application_url": "https://www.browserstack.com/careers",
        "source_url": "https://www.browserstack.com/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "Cloud & DevOps Engineering Intern",
        "company_name": "Druva",
        "company_domain": "druva.com",
        "location": "Pune",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech CSE/IT 2026/2027 graduates familiar with Linux, Docker, Python, and AWS.",
        "description_text": (
            "Automate CI/CD pipelines, containerized microservices, and cloud observability tooling in Pune."
        ),
        "application_deadline": None,
        "application_url": "https://www.druva.com/about/careers",
        "source_url": "https://www.druva.com/about/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "Software Engineer Intern (C++ Systems & Networking)",
        "company_name": "Postman",
        "company_domain": "postman.com",
        "location": "Bengaluru",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech/M.Tech CS students graduating in 2026/2027 with systems and networking fundamentals.",
        "description_text": (
            "Work on high-throughput network protocols, TCP sockets, concurrent execution engines, Node.js, "
            "and distributed backend services."
        ),
        "application_deadline": None,
        "application_url": "https://www.postman.com/company/careers/",
        "source_url": "https://www.postman.com/company/careers/",
        "source_platform": "company_careers",
    },
    {
        "title": "Frontend Developer Intern (React / TypeScript)",
        "company_name": "Groww",
        "company_domain": "groww.in",
        "location": "Bengaluru",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech students graduating in 2026 or 2027.",
        "description_text": (
            "Build responsive FinTech user experiences in Bengaluru with React, Next.js, TypeScript, and Tailwind CSS."
        ),
        "application_deadline": None,
        "application_url": "https://groww.in/careers",
        "source_url": "https://groww.in/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "Electronics & Embedded Systems Intern (Firmware / RTOS)",
        "company_name": "Agnikul Cosmos",
        "company_domain": "agnikul.in",
        "location": "Remote India",
        "is_remote_india": True,
        "employment_type": "Internship",
        "internship_duration": "3-6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech ECE/CSE/EE students graduating 2026/2027 with C, C++, embedded Linux, or RTOS skills.",
        "description_text": (
            "Develop real-time telemetry firmware, C/C++ POSIX multithreaded modules, and hardware-in-the-loop tooling."
        ),
        "application_deadline": None,
        "application_url": "https://agnikul.in/#/careers",
        "source_url": "https://agnikul.in/#/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "VLSI / RTL Design Verification Intern",
        "company_name": "Mindgrove Technologies",
        "company_domain": "mindgrovetech.in",
        "location": "Remote India",
        "is_remote_india": True,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech/M.Tech ECE/EE students graduating in 2026 or 2027 with Verilog/SystemVerilog.",
        "description_text": (
            "Assist semiconductor verification teams on SoC RTL verification using Verilog, SystemVerilog, Python, and C++."
        ),
        "application_deadline": None,
        "application_url": "https://www.mindgrovetech.in/careers",
        "source_url": "https://www.mindgrovetech.in/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "Data Scientist Intern (Analytics & ML)",
        "company_name": "Zomato",
        "company_domain": "zomato.com",
        "location": "Delhi NCR",
        "is_remote_india": False,
        "employment_type": "Internship",
        "internship_duration": "6 months",
        "stipend_text": None,
        "eligibility_criteria": "B.Tech/B.E. 2026/2027 graduates proficient in Python, SQL, PostgreSQL, and Machine Learning.",
        "description_text": (
            "Apply statistical modeling, ML ranking algorithms, and SQL analytics for hyperlocal marketplace teams in Gurugram (Delhi NCR)."
        ),
        "application_deadline": None,
        "application_url": "https://www.zomato.com/careers",
        "source_url": "https://www.zomato.com/careers",
        "source_platform": "company_careers",
    },
    {
        "title": "Software Engineer Intern — Agentic Workflows",
        "company_name": "YC India / Remote Startup Directory",
        "company_domain": "ycombinator.com",
        "location": "Remote India",
        "is_remote_india": True,
        "employment_type": "Internship",
        "internship_duration": "3-6 months",
        "stipend_text": None,
        "eligibility_criteria": "2026/2027 CS undergraduates with FastAPI, React, LangChain, and PostgreSQL experience.",
        "description_text": (
            "Remote India engineering internship at early-stage YC-backed AI startups building autonomous multi-agent products."
        ),
        "application_deadline": None,
        "application_url": "https://www.ycombinator.com/jobs",
        "source_url": "https://www.ycombinator.com/jobs",
        "source_platform": "yc_directory",
    },
]
