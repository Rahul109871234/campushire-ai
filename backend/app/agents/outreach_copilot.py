"""OutreachGenerationAgent: Generates concise, personalized drafts requiring explicit user approval."""
from __future__ import annotations

from typing import Any, Dict, Optional

from app.agents.base import BaseAgent
from app.core.llm import get_llm_provider
from app.core.logging import structured_log
from app.schemas.contracts import AgentResult


class OutreachGenerationAgent(BaseAgent):
    """Drafts student outreach messages across 6 channels; never auto-sends."""

    agent_name = "OutreachGenerationAgent"

    def _execute(
        self,
        channel: str,
        profile: Dict[str, Any],
        recipient_name: str = "",
        recipient_role: str = "",
        recipient_company: str = "",
        job_title: Optional[str] = None,
        job_url: Optional[str] = None,
        relationship_note: Optional[str] = None,
    ) -> AgentResult:
        logs = [structured_log("outreach_draft_started", channel=channel, company=recipient_company)]

        student_name = profile.get("full_name") or "Student"
        college = profile.get("institution") or "PDPM IIITDM Jabalpur"
        branch = profile.get("branch") or "Computer Science and Engineering"
        grad_year = profile.get("graduation_year")
        grad_phrase = f"Class of {grad_year} " if grad_year else ""
        langs = ", ".join((profile.get("programming_languages") or [])[:3]) or "Python and backend engineering"
        tools = ", ".join((profile.get("frameworks_and_tools") or [])[:4])
        projects = profile.get("projects") or []
        top_proj = projects[0]["title"] if projects else None

        first_recipient = recipient_name.split()[0] if recipient_name.strip() else "there"
        comp = recipient_company or "your team"
        role_ref = job_title or "Software / AI Engineering Intern"
        tech_highlight = f"{langs}" + (f" ({tools})" if tools else "")
        proj_line = f" Recently, I built {top_proj}." if top_proj else ""
        rel_line = f" ({relationship_note})" if relationship_note else ""

        subject: Optional[str] = None

        if channel == "linkedin_connection":
            body = (
                f"Hi {first_recipient}, I'm {student_name}, a {grad_phrase}{branch} undergrad at {college}{rel_line}. "
                f"I work with {tech_highlight} and have been following {comp}'s engineering work. "
                f"Would love to connect and learn from your experience!"
            )[:295]
        elif channel == "referral_request":
            subject = f"Referral request: {role_ref} at {comp} — {student_name} ({college})"
            body = (
                f"Hi {first_recipient},\n\n"
                f"Hope you're doing well{rel_line}. I'm {student_name}, a {grad_phrase}{branch} student at {college}, "
                f"building in {tech_highlight}.{proj_line}\n\n"
                f"I came across the {role_ref} opening at {comp}"
                + (f" ({job_url})" if job_url else "")
                + " and noticed strong overlap with my systems and AI project work. "
                f"If you find my background relevant, would you be comfortable sharing a referral or brief guidance?\n\n"
                f"Thank you for your time,\n{student_name}"
            )
        elif channel == "founder_outreach":
            subject = f"Contributing to {comp} engineering — {student_name} ({college})"
            body = (
                f"Hi {first_recipient},\n\n"
                f"I'm {student_name} ({grad_phrase}{branch}, {college}). I've been following what you and the team "
                f"are building at {comp} and love your product direction.\n\n"
                f"My core stack is {tech_highlight}.{proj_line} I'm looking for an internship in "
                f"{', '.join((profile.get('preferred_locations') or ['Bengaluru / Hyderabad'])[:2])} where I can ship production code fast.\n\n"
                f"If there's room for an engineering intern on the team, I'd be grateful to share my resume or a quick demo.\n\n"
                f"Best regards,\n{student_name}"
            )
        elif channel == "recruiter_email":
            subject = f"Application: {role_ref} | {student_name} ({college} {grad_phrase.strip()})"
            body = (
                f"Hello {first_recipient},\n\n"
                f"I'm writing to express interest in the {role_ref} role at {comp}"
                + (f" ({job_url})" if job_url else "")
                + f". I am pursuing {profile.get('degree') or 'B.Tech'} in {branch} at {college}"
                + (f", graduating in {grad_year}" if grad_year else "")
                + f".\n\nTechnical skills: {tech_highlight}.{proj_line}\n\n"
                f"I have attached my resume and would welcome the chance to interview.\n\n"
                f"Regards,\n{student_name}"
            )
        elif channel == "follow_up":
            subject = f"Quick follow-up: {role_ref} at {comp} — {student_name}"
            body = (
                f"Hi {first_recipient},\n\n"
                f"Wanted to kindly follow up on my previous note regarding the {role_ref} opportunity at {comp}. "
                f"I remain very excited about contributing my background in {tech_highlight} and would appreciate "
                f"any update when convenient.\n\nBest,\n{student_name}"
            )
        else:  # community_post
            subject = f"[Verified Opportunity] {role_ref} at {comp}"
            body = (
                f"Sharing an opportunity for IIITDM Jabalpur peers:\n"
                f"• Role: {role_ref}\n"
                f"• Company: {comp}\n"
                f"• Link: {job_url or 'Official careers page'}\n"
                f"• Key Stack: {tech_highlight}\n"
                f"Please verify graduation year eligibility on the official link before applying."
            )

        llm = get_llm_provider()
        llm_used = "local_deterministic"
        if llm is not None:
            system_msg = (
                "You are CampusHire AI Outreach Copilot. Write a concise, natural, high-signal outreach message. "
                "STRICT RULE: Only mention skills, college, graduation year, and projects explicitly provided in the student JSON. "
                "Never invent metrics, companies, or GPA. Keep LinkedIn connection requests under 290 characters."
            )
            user_msg = (
                f"Channel: {channel}\n"
                f"Recipient: {recipient_name or 'Hiring Team'} ({recipient_role}) at {comp}\n"
                f"Target Role: {role_ref} | Link: {job_url or 'N/A'}\n"
                f"Relationship Note: {relationship_note or 'None'}\n"
                f"Current Undergraduate Student Facts: Name={student_name}, College={college}, Degree={profile.get('degree') or 'B.Tech'}, Branch={branch}, GradYear={grad_year}, "
                f"Skills={tech_highlight}, TopProject={top_proj or 'N/A'}\n"
                f"Return ONLY the message body (no subject line, no markdown code blocks)."
            )
            generated = llm.complete(system_msg, user_msg, max_tokens=320, temperature=0.35)
            if generated:
                body = generated[:295] if channel == "linkedin_connection" else generated
                llm_used = llm.name

        logs.append(structured_log("outreach_draft_completed", channel=channel, llm_provider=llm_used, approval_status="pending_review"))
        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={
                "channel": channel,
                "recipient_name": recipient_name,
                "recipient_role": recipient_role,
                "recipient_company": comp,
                "subject": subject,
                "body": body,
                "approval_status": "pending_review",
            },
            logs=logs,
            source_references=[u for u in [job_url] if u],
        )
