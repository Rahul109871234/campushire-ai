"""Read-only IMAP & recruitment status email classifier (never sends or modifies mail)."""
from __future__ import annotations

import email
import imaplib
import re
from datetime import date, datetime, timedelta
from email.header import decode_header
from email.utils import parseaddr, parsedate_to_datetime
from typing import Any, Dict, List, Optional


STAGE_RULES = [
    (
        "Offer",
        "Offer",
        re.compile(
            r"\b(?:pleased\s+to\s+offer|offer\s+letter|offer\s+of\s+(?:employment|internship)|congratulations.*offer)\b",
            re.I,
        ),
        "Review offer details and respond before deadline",
    ),
    (
        "Rejected",
        "Rejected",
        re.compile(
            r"\b(?:unfortunately|not\s+moving\s+forward|decided\s+to\s+move\s+forward\s+with\s+other|other\s+candidates|application\s+was\s+not\s+selected|position\s+has\s+been\s+filled|we\s+regret\s+to\s+inform)\b",
            re.I,
        ),
        "Archive role and focus on similar verified openings",
    ),
    (
        "Interviewing",
        "HR / Final Round",
        re.compile(
            r"\b(?:hr\s+round|hr\s+interview|final\s+round|hiring\s+manager\s+(?:chat|round|interview))\b",
            re.I,
        ),
        "Prepare behavioral stories and compensation/availability clarity",
    ),
    (
        "Interviewing",
        "Technical Interview",
        re.compile(
            r"\b(?:technical\s+(?:round|interview|screen)|schedule\s+(?:an|your)\s+interview|interview\s+invitation|shortlisted\s+for\s+(?:the\s+)?interview|calendly\.com|zoom\.us|meet\.google\.com)\b",
            re.I,
        ),
        "Review system design, resume projects, and role core stack",
    ),
    (
        "Interviewing",
        "Online Assessment",
        re.compile(
            r"\b(?:online\s+assessment|coding\s+(?:test|challenge|assessment)|hackerrank|codesignal|codility|mettl|shl\s+assessment|take[-\s]home\s+(?:assignment|test))\b",
            re.I,
        ),
        "Complete online assessment before expiry deadline",
    ),
    (
        "Applied",
        "Applied",
        re.compile(
            r"\b(?:thank\s+you\s+for\s+applying|thanks\s+for\s+applying|application\s+(?:has\s+been\s+)?received|we\s+(?:have\s+)?received\s+your\s+application|your\s+application\s+(?:to|at|was\s+sent)|successfully\s+applied)\b",
            re.I,
        ),
        "Follow up after 5 days via recruiter or warm referral",
    ),
]

IGNORE_SENDERS = ("noreply@linkedin.com", "jobalerts", "newsletter", "digest", "marketing")
KNOWN_ATS_PLATFORMS = (
    ("greenhouse", "Greenhouse"),
    ("lever.co", "Lever"),
    ("ashbyhq", "Ashby"),
    ("myworkday", "Workday"),
    ("internshala", "Internshala"),
    ("instahyre", "Instahyre"),
    ("unstop", "Unstop"),
    ("naukri", "Naukri"),
    ("linkedin", "LinkedIn"),
    ("hackerrank", "HackerRank"),
    ("codesignal", "CodeSignal"),
)


def _decode_header_str(val: Optional[str]) -> str:
    if not val:
        return ""
    parts: List[str] = []
    for chunk, enc in decode_header(val):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(enc or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts).strip()


def _extract_company_and_role(subject: str, body: str, sender: str) -> tuple[str, str]:
    subj = (subject or "").strip()
    combined = f"{subj}\n{body[:1500]}"

    # Try explicit subject/body company patterns
    company = ""
    for pat in (
        re.compile(r"(?:applying\s+to|application\s+(?:to|at|with)|interview\s+(?:at|with)|assessment\s+(?:from|for)|offer\s+from)\s+([A-Z][A-Za-z0-9.&'\- ]{1,40})", re.I),
        re.compile(r"([A-Z][A-Za-z0-9.&'\-]{1,30})\s+(?:Team|Careers|Recruiting|Talent|Hiring)\b"),
    ):
        m = pat.search(combined)
        if m:
            cand = re.split(r"\s+(?:for|regarding|on|role|position|intern)\b|[\n,|—\-]", m.group(1).strip())[0].strip()
            if cand and len(cand) >= 2 and cand.lower() not in ("the", "our", "your", "this", "an"):
                company = cand
                break

    if not company and sender:
        disp_name, addr = parseaddr(sender)
        disp_clean = re.sub(r"\b(?:careers|recruiting|talent|no-?reply|jobs|hr|hiring|team|via\s+\w+)\b", "", disp_name or "", flags=re.I).strip(" -|<>")
        if disp_clean and len(disp_clean) >= 2:
            company = disp_clean
        elif "@" in addr:
            dom = addr.split("@", 1)[1].lower()
            root = dom.split(".")[0]
            if root not in ("gmail", "yahoo", "outlook", "greenhouse", "greenhouse-mail", "lever", "ashbyhq", "myworkday"):
                company = root.title()

    role = ""
    for pat in (
        re.compile(r"(?:for\s+the\s+|role\s+of\s+|position[:\s]+)([A-Za-z0-9/+#,&.\- ]{4,75}?(?:Intern|Internship|Engineer|Developer|Scientist|Analyst))", re.I),
        re.compile(r"([A-Za-z0-9/+#,&.\- ]{4,65}?(?:Intern|Internship|SDE|Software\s+Engineer|Backend|Full\s+Stack|AI\s+Engineer|ML\s+Engineer))", re.I),
    ):
        m = pat.search(subj) or pat.search(body[:1000])
        if m:
            role = m.group(1).strip(" .:-|,")
            break

    return company or "Tracked Employer", role or "Software / Engineering Intern"


def _detect_email_platform(sender: str, body: str) -> str:
    low = f"{sender} {body[:1200]}".lower()
    for tok, label in KNOWN_ATS_PLATFORMS:
        if tok in low:
            return label
    return "Email Sync"


def classify_application_email(
    subject: str,
    body: str,
    sender: str = "",
    received_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Classify a single recruitment email into status + stage + company/role."""
    text = f"{subject or ''}\n{body or ''}"
    for status, stage, pat, next_action in STAGE_RULES:
        m = pat.search(text)
        if m:
            company, role = _extract_company_and_role(subject, body, sender)
            ev_date = (received_date or "").strip()[:10] or date.today().isoformat()
            platform = _detect_email_platform(sender, body)
            return {
                "matched": True,
                "status": status,
                "process_stage": stage,
                "company_name": company,
                "role_title": role,
                "source_platform": platform,
                "event_date": ev_date,
                "next_action": next_action,
                "signal": m.group(0),
            }
    return {"matched": False}


def _extract_email_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        parts: List[str] = []
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if ctype == "text/plain" and "attachment" not in disp.lower():
                raw = part.get_payload(decode=True)
                if raw:
                    parts.append(raw.decode(part.get_content_charset() or "utf-8", errors="replace"))
        if parts:
            return "\n".join(parts)[:5000]
    raw = msg.get_payload(decode=True)
    if isinstance(raw, bytes):
        return raw.decode(msg.get_content_charset() or "utf-8", errors="replace")[:5000]
    return str(msg.get_payload() or "")[:5000]


def fetch_recent_imap_emails(
    host: str,
    port: int,
    email_addr: str,
    password: str,
    days_back: int = 30,
    limit: int = 60,
) -> List[Dict[str, str]]:
    """Read-only IMAP scan of recent inbox messages (never marks read or sends)."""
    since_str = (date.today() - timedelta(days=max(1, days_back))).strftime("%d-%b-%Y")
    messages: List[Dict[str, str]] = []
    conn = imaplib.IMAP4_SSL(host, port)
    try:
        conn.login(email_addr, password)
        conn.select("INBOX", readonly=True)
        typ, data = conn.search(None, f'(SINCE "{since_str}")')
        if typ != "OK" or not data or not data[0]:
            return []
        ids = data[0].split()[-limit:]
        for msg_id in reversed(ids):
            t2, mdata = conn.fetch(msg_id, "(RFC822)")
            if t2 != "OK" or not mdata or not isinstance(mdata[0], tuple):
                continue
            msg = email.message_from_bytes(mdata[0][1])
            sender = _decode_header_str(msg.get("From"))
            if any(ig in sender.lower() for ig in IGNORE_SENDERS):
                continue
            subject = _decode_header_str(msg.get("Subject"))
            date_hdr = msg.get("Date")
            ev_date = date.today().isoformat()
            if date_hdr:
                try:
                    ev_date = parsedate_to_datetime(date_hdr).date().isoformat()
                except Exception:
                    pass
            body = _extract_email_body(msg)
            messages.append(
                {
                    "sender": sender,
                    "subject": subject,
                    "body": body,
                    "received_date": ev_date,
                }
            )
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    return messages
