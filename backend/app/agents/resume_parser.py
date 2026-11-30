"""ResumeParserAgent: Extracts verifiable structured profiles without fabricating data."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from app.agents.base import BaseAgent
from app.core.llm import get_embedding_provider
from app.core.logging import structured_log
from app.schemas.contracts import (
    AgentResult,
    ExperienceItem,
    ProjectItem,
    StructuredResumeProfile,
)

# Canonical skill taxonomies (exact boundary matching against extracted text only)
PROGRAMMING_LANGUAGES = [
    ("Python", r"\bpython\b"),
    ("Java", r"\bjava\b(?!script)"),
    ("C++", r"(?:c\+\+|cpp)"),
    ("C", r"(?<![a-z+#])c(?![+#a-z0-9])"),
    ("JavaScript", r"\b(?:javascript|js)\b"),
    ("TypeScript", r"\b(?:typescript|ts)\b"),
    ("Go", r"\b(?:golang|go)\b"),
    ("Rust", r"\brust\b"),
    ("SQL", r"\bsql\b"),
    ("Verilog", r"\bverilog\b"),
    ("SystemVerilog", r"\bsystemverilog\b"),
    ("VHDL", r"\bvhdl\b"),
    ("MATLAB", r"\bmatlab\b"),
    ("Bash", r"\b(?:bash|shell scripting)\b"),
]

FRAMEWORKS_AND_TOOLS = [
    ("React", r"\breact(?:\.js|js)?\b"),
    ("Next.js", r"\bnext(?:\.js|js)\b"),
    ("Node.js", r"\bnode(?:\.js|js)?\b"),
    ("Express", r"\bexpress(?:\.js|js)?\b"),
    ("FastAPI", r"\bfastapi\b"),
    ("Flask", r"\bflask\b"),
    ("Django", r"\bdjango\b"),
    ("Spring Boot", r"\bspring\s*boot\b"),
    ("PostgreSQL", r"\b(?:postgresql|postgres)\b"),
    ("MySQL", r"\bmysql\b"),
    ("MongoDB", r"\bmongodb\b"),
    ("Redis", r"\bredis\b"),
    ("Docker", r"\bdocker\b"),
    ("Kubernetes", r"\bkubernetes|k8s\b"),
    ("PyTorch", r"\bpytorch\b"),
    ("TensorFlow", r"\btensorflow\b"),
    ("Scikit-learn", r"\bscikit-learn|sklearn\b"),
    ("LangChain", r"\blangchain\b"),
    ("LangGraph", r"\blanggraph\b"),
    ("Hugging Face", r"\bhugging\s*face|transformers\b"),
    ("Tailwind CSS", r"\btailwind(?:\s*css)?\b"),
    ("Git", r"\bgit\b"),
    ("Linux", r"\blinux\b"),
    ("AWS", r"\baws\b"),
    ("GCP", r"\bgcp|google cloud\b"),
]

DOMAINS_AND_CONCEPTS = [
    ("Machine Learning", r"\bmachine\s+learning|\bml\b"),
    ("Deep Learning", r"\bdeep\s+learning\b"),
    ("Natural Language Processing", r"\bnlp\b|natural\s+language\s+processing"),
    ("Generative AI", r"\bgenerative\s+ai|\bgenai\b|\bllm"),
    ("AI Agents", r"\bai\s+agents?\b|\bagentic\s+ai\b|\bmulti-agent\b"),
    ("Distributed Systems", r"\bdistributed\s+systems?\b"),
    ("TCP Sockets", r"\btcp(?:/ip)?\s+sockets?\b|\bsocket\s+programming\b"),
    ("POSIX Threads", r"\bposix\s+threads?\b|\bpthreads?\b"),
    ("Competitive Programming", r"\bcompetitive\s+programming\b|\bcodeforces\b|\bleetcode\b"),
    ("Data Structures & Algorithms", r"\bdata\s+structures|\bd\.?s\.?a\.?\b|\balgorithms\b"),
    ("Operating Systems", r"\boperating\s+systems?\b"),
    ("Computer Networks", r"\bcomputer\s+networks?\b"),
    ("Embedded Systems", r"\bembedded\s+systems?\b|\bmicrocontrollers?\b|\brtos\b"),
    ("VLSI / Semiconductor", r"\bvlsi\b|\bsemiconductor\b|\brtl\b|\bfpga\b|\basics?\b"),
    ("Cloud / DevOps", r"\bdevops\b|\bci/cd\b|\bcloud\s+infrastructure\b"),
    ("Backend Development", r"\bbackend\b|\brest\s*api"),
    ("Full Stack Development", r"\bfull\s*-?\s*stack\b"),
]

INDIAN_CITIES = [
    ("Bengaluru", r"\b(?:bengaluru|bangalore)\b"),
    ("Hyderabad", r"\bhyderabad\b"),
    ("Pune", r"\bpune\b"),
    ("Mumbai", r"\bmumbai\b"),
    ("Delhi NCR", r"\b(?:delhi\s*ncr|new\s*delhi|delhi|gurgaon|gurugram|noida)\b"),
    ("Remote India", r"\bremote(?:\s+india)?\b"),
]

SECTION_HEADERS = {
    "education": re.compile(r"^(?:education|academics|academic\s+background)\b", re.I),
    "skills": re.compile(r"^(?:skills|technical\s+skills|technologies|tech\s+stack)\b", re.I),
    "projects": re.compile(r"^(?:projects|key\s+projects|academic\s+projects|personal\s+projects)\b", re.I),
    "experience": re.compile(r"^(?:experience|work\s+experience|internships|research\s+experience)\b", re.I),
    "achievements": re.compile(r"^(?:achievements|honors|awards|accomplishments)\b", re.I),
    "certifications": re.compile(r"^(?:certifications?|courses|licenses)\b", re.I),
    "preferences": re.compile(r"^(?:preferences|availability|target\s+roles|location\s+preferences)\b", re.I),
}


def _extract_matches(text: str, catalog: List[Tuple[str, str]]) -> List[str]:
    found: List[str] = []
    lower = text.lower()
    for label, pattern in catalog:
        if re.search(pattern, lower, re.I):
            found.append(label)
    return found


def _split_sections(lines: List[str]) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {"header": []}
    current = "header"
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        matched_section: Optional[str] = None
        if len(stripped) <= 45:
            for sec_name, pat in SECTION_HEADERS.items():
                if pat.match(stripped.rstrip(":")):
                    matched_section = sec_name
                    break
        if matched_section:
            current = matched_section
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(stripped)
    return sections


class ResumeParserAgent(BaseAgent):
    """Parses student resumes into verified structured JSON + semantic embeddings."""

    agent_name = "ResumeParserAgent"

    def _execute(
        self,
        raw_text: str,
        filename: str = "resume.txt",
        override_name: Optional[str] = None,
        override_college: Optional[str] = None,
        override_grad_year: Optional[int] = None,
        override_locations: Optional[List[str]] = None,
    ) -> AgentResult:
        logs = [structured_log("parse_started", filename=filename, chars=len(raw_text))]
        warnings: List[str] = []
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        sections = _split_sections(lines)

        # Contact & identity
        email_m = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", raw_text)
        phone_m = re.search(r"(?:\+91[\s\-]?)?[6-9]\d{9}\b", raw_text)
        email = email_m.group(0) if email_m else None
        phone = phone_m.group(0) if phone_m else None

        full_name = override_name
        if not full_name and sections["header"]:
            first_line = sections["header"][0]
            if not re.search(r"@|http|resume|curriculum|\d{4}", first_line, re.I) and 2 <= len(first_line.split()) <= 4:
                full_name = first_line
        if not full_name:
            warnings.append("Candidate full name was not unambiguously detected in header.")

        # Education, institution, degree, branch, graduation year
        edu_text = "\n".join(sections.get("education", [])) or raw_text[:1500]
        institution = override_college
        if not institution:
            inst_m = re.search(
                r"((?:PDPM\s+)?IIITDM\s+Jabalpur|Indian\s+Institute\s+of\s+[^\n,|]+|NIT\s+[A-Za-z\s]+|IIT\s+[A-Za-z\s]+|[A-Z][A-Za-z\s&]+(?:University|Institute\s+of\s+Technology|College))",
                edu_text,
                re.I,
            )
            if inst_m:
                institution = inst_m.group(1).strip()

        degree_m = re.search(r"\b(B\.?\s*Tech|M\.?\s*Tech|B\.?\s*E\.?|B\.?\s*Sc|M\.?\s*Sc|Dual\s+Degree|Ph\.?\s*D)\b", edu_text, re.I)
        degree = degree_m.group(1).replace(" ", "") if degree_m else None

        branch = None
        if re.search(r"\b(?:CSE|Computer\s+Science(?:\s+and\s+Engineering)?)\b", edu_text, re.I):
            branch = "Computer Science and Engineering"
        elif re.search(r"\b(?:ECE|Electronics\s+and\s+Communication(?:\s+Engineering)?)\b", edu_text, re.I):
            branch = "Electronics and Communication Engineering"
        elif re.search(r"\b(?:Mechanical\s+Engineering|ME)\b", edu_text, re.I):
            branch = "Mechanical Engineering"
        elif re.search(r"\b(?:Smart\s+Manufacturing|Design)\b", edu_text, re.I):
            branch = "Smart Manufacturing / Design"

        grad_year = override_grad_year
        if not grad_year:
            gy_m = re.search(
                r"(?:graduat(?:ing|ion)(?:\s+(?:in|year))?[:\s\-]*|batch(?:\s+of)?[:\s\-]*|20\d{2}\s*[–\-]\s*)(202\d|203\d)",
                edu_text,
                re.I,
            )
            if gy_m:
                grad_year = int(gy_m.group(1))
        if not grad_year:
            warnings.append("Graduation year not explicitly stated; eligibility checks will flag unknown graduation year.")

        cgpa_m = re.search(r"\b(?:CGPA|CPI|GPA)[:\s]*(\d\.\d{1,2}(?:\s*/\s*10)?)\b", edu_text, re.I)
        cgpa = cgpa_m.group(1) if cgpa_m else None

        # Skills & concepts
        languages = _extract_matches(raw_text, PROGRAMMING_LANGUAGES)
        frameworks = _extract_matches(raw_text, FRAMEWORKS_AND_TOOLS)
        domains = _extract_matches(raw_text, DOMAINS_AND_CONCEPTS)

        # Projects
        projects: List[ProjectItem] = []
        for ln in sections.get("projects", []):
            clean = ln.lstrip("•-* ").strip()
            if not clean:
                continue
            if ":" in clean and len(clean.split(":")[0]) <= 70:
                title, desc = clean.split(":", 1)
                techs = _extract_matches(clean, PROGRAMMING_LANGUAGES + FRAMEWORKS_AND_TOOLS + DOMAINS_AND_CONCEPTS)
                projects.append(ProjectItem(title=title.strip(), description=desc.strip(), technologies=techs))
            elif len(clean) <= 90 and not projects:
                techs = _extract_matches(clean, PROGRAMMING_LANGUAGES + FRAMEWORKS_AND_TOOLS)
                projects.append(ProjectItem(title=clean, description="", technologies=techs))
            elif projects and ln.startswith(("•", "-", "*")):
                projects[-1].description = (projects[-1].description + " " + clean).strip()
                extra_techs = _extract_matches(clean, PROGRAMMING_LANGUAGES + FRAMEWORKS_AND_TOOLS)
                projects[-1].technologies = sorted(set(projects[-1].technologies + extra_techs))
            else:
                techs = _extract_matches(clean, PROGRAMMING_LANGUAGES + FRAMEWORKS_AND_TOOLS)
                projects.append(ProjectItem(title=clean[:75], description=clean, technologies=techs))

        # Experience
        experience: List[ExperienceItem] = []
        for ln in sections.get("experience", []):
            clean = ln.lstrip("•-* ").strip()
            if not clean:
                continue
            if " at " in clean.lower() or "|" in clean:
                parts = re.split(r"\s+\|\s+|\s+at\s+", clean, maxsplit=2, flags=re.I)
                role = parts[0].strip()
                org = parts[1].strip() if len(parts) > 1 else "Unspecified"
                dur = parts[2].strip() if len(parts) > 2 else None
                experience.append(ExperienceItem(role=role, organization=org, duration=dur, highlights=[]))
            elif experience:
                experience[-1].highlights.append(clean)

        achievements = [ln.lstrip("•-* ").strip() for ln in sections.get("achievements", []) if ln.strip()]
        certifications = [ln.lstrip("•-* ").strip() for ln in sections.get("certifications", []) if ln.strip()]

        # Preferences & availability
        pref_text = "\n".join(sections.get("preferences", [])) or raw_text
        preferred_locations = override_locations if override_locations else _extract_matches(pref_text, INDIAN_CITIES)

        avail_m = re.search(
            r"(?:availability|duration|available)[:\s\-]*([^\n;,.]+(?:months?|summer|winter|immediate|202\d))",
            raw_text,
            re.I,
        )
        availability_duration = avail_m.group(1).strip() if avail_m else None

        # Target role inference strictly from skills/domains present
        target_roles = self._infer_target_roles(languages, frameworks, domains)

        profile = StructuredResumeProfile(
            full_name=full_name,
            email=email,
            phone=phone,
            institution=institution,
            degree=degree,
            branch=branch,
            graduation_year=grad_year,
            cgpa=cgpa,
            programming_languages=languages,
            frameworks_and_tools=frameworks,
            domains_and_concepts=domains,
            projects=projects,
            experience=experience,
            achievements=achievements,
            certifications=certifications,
            preferred_locations=preferred_locations,
            availability_duration=availability_duration,
            target_roles=target_roles,
        )

        # Build canonical semantic text for embedding
        embed_input = " | ".join(
            filter(
                None,
                [
                    institution or "",
                    branch or "",
                    " ".join(languages),
                    " ".join(frameworks),
                    " ".join(domains),
                    " ".join(p.title + " " + p.description for p in projects),
                    " ".join(target_roles),
                ],
            )
        )
        provider = get_embedding_provider()
        vector = provider.embed(embed_input or raw_text[:2000])

        logs.append(
            structured_log(
                "parse_completed",
                languages_count=len(languages),
                frameworks_count=len(frameworks),
                projects_count=len(projects),
                embedding_provider=provider.name,
            )
        )

        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={
                "structured_profile": profile.model_dump(),
                "embedding_vector": vector,
                "embedding_provider": provider.name,
                "embedding_dimension": len(vector),
                "parser_warnings": warnings,
            },
            logs=logs,
            source_references=[f"uploaded_file:{filename}"],
            warnings=warnings,
        )

    @staticmethod
    def _infer_target_roles(languages: List[str], frameworks: List[str], domains: List[str]) -> List[str]:
        roles: List[str] = []
        s = set(languages + frameworks + domains)
        if {"Python", "Java", "C++"} & s:
            roles.append("Software Development Engineer Intern")
        if {"FastAPI", "Flask", "Node.js", "Express", "PostgreSQL", "Redis", "Distributed Systems"} & s:
            roles.append("Backend Developer Intern")
        if {"React", "Next.js"} & s and ({"FastAPI", "Node.js", "Express", "Flask"} & s):
            roles.append("Full Stack Developer Intern")
        if {"Machine Learning", "Natural Language Processing", "PyTorch", "TensorFlow", "Scikit-learn"} & s:
            roles.extend(["Machine Learning Intern", "Data Scientist Intern"])
        if {"LangChain", "AI Agents", "Generative AI"} & s:
            roles.extend(["AI Engineer Intern", "Generative AI / Agentic AI Intern"])
        if {"Docker", "Kubernetes", "AWS", "GCP", "Cloud / DevOps"} & s:
            roles.append("Cloud / DevOps Intern")
        if {"Embedded Systems", "TCP Sockets", "POSIX Threads"} & s and "C++" in s:
            roles.append("Systems / Embedded Engineering Intern")
        if "VLSI / Semiconductor" in s:
            roles.append("VLSI / Semiconductor Intern")
        # Deduplicate preserving order
        return list(dict.fromkeys(roles))
