"""Base agent interface and central orchestrator with retry logic and audit persistence."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List

from app.core.logging import get_logger, structured_log
from app.schemas.contracts import AgentResult


class BaseAgent(ABC):
    """All CampusHire AI agents inherit from BaseAgent."""

    agent_name: str = "BaseAgent"

    def __init__(self) -> None:
        self.logger = get_logger(self.agent_name)

    @abstractmethod
    def _execute(self, **kwargs: Any) -> AgentResult:
        """Execute core agent task and return a structured AgentResult."""

    def run_with_retry(self, max_retries: int = 2, backoff_sec: float = 0.4, **kwargs: Any) -> AgentResult:
        logs: List[Dict[str, Any]] = []
        last_error: str = ""
        start = time.perf_counter()

        for attempt in range(1, max_retries + 2):
            logs.append(structured_log("attempt_started", agent=self.agent_name, attempt=attempt))
            try:
                result = self._execute(**kwargs)
                elapsed_ms = int((time.perf_counter() - start) * 1000)
                result.logs = logs + result.logs
                result.duration_ms = elapsed_ms
                return result
            except Exception as exc:
                last_error = str(exc)
                self.logger.warning("%s attempt %d failed: %s", self.agent_name, attempt, last_error)
                logs.append(structured_log("attempt_failed", agent=self.agent_name, attempt=attempt, error=last_error))
                if attempt <= max_retries:
                    time.sleep(backoff_sec * attempt)

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return AgentResult(
            agent_name=self.agent_name,
            status="failed",
            data={},
            logs=logs,
            source_references=[],
            warnings=[f"Agent failed after {max_retries + 1} attempts: {last_error}"],
            duration_ms=elapsed_ms,
        )
