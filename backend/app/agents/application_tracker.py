"""ApplicationTrackingAgent: Tracks applications, interviews, offers, and due follow-up reminders."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent
from app.core.logging import structured_log
from app.schemas.contracts import AgentResult


def _parse_iso_date(raw: Optional[str]) -> Optional[date]:
    if not raw:
        return None
    clean = raw.strip().split(" ")[0].split("T")[0]
    for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(clean, fmt).date()
        except ValueError:
            continue
    return None


def days_until_follow_up(follow_up_date: Optional[str], status: str) -> Optional[int]:
    if status in ("Offer", "Rejected"):
        return None
    d = _parse_iso_date(follow_up_date)
    if not d:
        return None
    return (d - date.today()).days


def default_follow_up_date(applied_date_str: Optional[str] = None, days: int = 5) -> str:
    base = _parse_iso_date(applied_date_str) or date.today()
    return (base + timedelta(days=days)).isoformat()


def is_follow_up_due(follow_up_date: Optional[str], status: str, horizon_days: int = 3) -> bool:
    if not follow_up_date or status in ("Offer", "Rejected"):
        return False
    d = _parse_iso_date(follow_up_date)
    return bool(d and d <= (date.today() + timedelta(days=horizon_days)))


class ApplicationTrackingAgent(BaseAgent):
    """Evaluates application funnel health and surfaces follow-up reminders."""

    agent_name = "ApplicationTrackingAgent"

    def _execute(self, applications: List[Dict[str, Any]]) -> AgentResult:
        logs = [structured_log("tracker_summary_started", count=len(applications))]
        counts = {"Saved": 0, "Applied": 0, "Interviewing": 0, "Offer": 0, "Rejected": 0}
        due_reminders: List[Dict[str, Any]] = []

        for app in applications:
            st = app.get("status", "Saved")
            counts[st] = counts.get(st, 0) + 1
            if is_follow_up_due(app.get("follow_up_date"), st):
                due_reminders.append(
                    {
                        "application_id": app["id"],
                        "company_name": app["company_name"],
                        "role_title": app["role_title"],
                        "follow_up_date": app["follow_up_date"],
                    }
                )

        logs.append(structured_log("tracker_summary_completed", due_reminders=len(due_reminders)))
        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={"counts": counts, "due_reminders": due_reminders},
            logs=logs,
        )
