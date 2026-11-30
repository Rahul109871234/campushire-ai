"""JobMatchingAgent: Semantic + structured multi-factor alignment scoring (Phase 3)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent
from app.core.config import settings
from app.core.llm import cosine_similarity
from app.core.logging import structured_log
from app.schemas.contracts import AgentResult


DEFAULT_WEIGHTS = {
    "skills": settings.match_weight_skills,
    "projects": settings.match_weight_projects,
    "role": settings.match_weight_role,
    "eligibility": settings.match_weight_eligibility,
    "location": settings.match_weight_location,
}


class JobMatchingAgent(BaseAgent):
    """Scores jobs against a student resume using configurable rubric weights.

    Strictly represents technical/logistical alignment; never claims hiring probability.
    """

    agent_name = "JobMatchingAgent"

    @staticmethod
    def _normalize_weights(custom_weights: Optional[Dict[str, float]]) -> Dict[str, float]:
        w = dict(DEFAULT_WEIGHTS)
        if custom_weights:
            for k in w:
                if k in custom_weights and custom_weights[k] >= 0:
                    w[k] = float(custom_weights[k])
        total = sum(w.values())
        if total <= 0:
            return dict(DEFAULT_WEIGHTS)
        return {k: round(v / total, 4) for k, v in w.items()}

    def _score_single_job(
        self,
        profile: Dict[str, Any],
        resume_vector: List[float],
        job: Dict[str, Any],
        weights: Dict[str, float],
    ) -> Dict[str, Any]:
        student_langs = set(profile.get("programming_languages") or [])
        student_fw = set(profile.get("frameworks_and_tools") or [])
        student_domains = set(profile.get("domains_and_concepts") or [])
        student_all_skills = student_langs | student_fw | student_domains
        student_lower_skills = {s.lower(): s for s in student_all_skills}

        req_skills: List[str] = job.get("required_skills") or []
        matched_skills = [s for s in req_skills if s.lower() in student_lower_skills]
        missing_skills = [s for s in req_skills if s.lower() not in student_lower_skills]

        semantic_sim = max(0.0, cosine_similarity(resume_vector, job.get("embedding_vector") or []))

        # 1. Technical skill alignment (0 - 100 scale before weighting)
        if req_skills:
            overlap_ratio = len(matched_skills) / len(req_skills)
            skill_pct = min(100.0, (0.75 * overlap_ratio + 0.25 * semantic_sim) * 100.0)
        else:
            skill_pct = min(100.0, semantic_sim * 100.0)

        # 2. Project relevance (0 - 100 scale)
        projects = profile.get("projects") or []
        proj_techs = {t.lower() for p in projects for t in (p.get("technologies") or [])}
        proj_blob = " ".join(
            f"{p.get('title', '')} {p.get('description', '')}" for p in projects
        ).lower()
        proj_matches = [
            s for s in req_skills if s.lower() in proj_techs or s.lower() in proj_blob
        ]
        if projects and req_skills:
            proj_pct = min(100.0, (0.65 * (len(proj_matches) / len(req_skills)) + 0.35 * semantic_sim) * 100.0)
        elif projects:
            proj_pct = min(100.0, semantic_sim * 100.0)
        else:
            proj_pct = 20.0

        # 3. Role alignment (0 - 100 scale)
        target_roles = [r.lower() for r in (profile.get("target_roles") or [])]
        job_role = (job.get("role_category") or "").lower()
        job_title = (job.get("title") or "").lower()
        if any(job_role in tr or tr in job_role for tr in target_roles):
            role_pct = 100.0
        elif any(tok in job_title for tr in target_roles for tok in tr.split() if len(tok) > 3 and tok != "intern"):
            role_pct = 75.0
        else:
            role_pct = 30.0

        # 4. Graduation year & eligibility (0 - 100 scale)
        grad_year = profile.get("graduation_year")
        elig_years: List[int] = job.get("eligible_grad_years") or []
        elig_concerns: List[str] = []
        if not grad_year:
            elig_pct = 55.0
            elig_concerns.append("Student graduation year missing from resume; verify batch eligibility manually.")
        elif not elig_years:
            elig_pct = 70.0
            elig_concerns.append("Employer did not explicitly state eligible graduation years in source text.")
        elif grad_year in elig_years:
            elig_pct = 100.0
        else:
            elig_pct = 20.0
            elig_concerns.append(
                f"Eligibility mismatch risk: listing specifies {elig_years} batch, student graduates in {grad_year}."
            )

        if job.get("verification_status") == "Expired":
            elig_pct = 0.0
            elig_concerns.append("Listing appears expired or closed at source.")
        if job.get("is_suspicious"):
            elig_pct = 0.0
            elig_concerns.append("Listing flagged as suspicious during verification.")

        # 5. Location & availability (0 - 100 scale)
        pref_locs = {l.lower() for l in (profile.get("preferred_locations") or [])}
        job_loc = (job.get("location") or "").lower()
        is_remote = bool(job.get("is_remote_india"))
        if not pref_locs:
            loc_pct = 75.0
        elif job_loc in pref_locs or (is_remote and "remote india" in pref_locs):
            loc_pct = 100.0
        elif is_remote:
            loc_pct = 85.0
        else:
            loc_pct = 35.0

        total_score = round(
            skill_pct * weights["skills"]
            + proj_pct * weights["projects"]
            + role_pct * weights["role"]
            + elig_pct * weights["eligibility"]
            + loc_pct * weights["location"],
            2,
        )

        # Explanations & recommendations
        reasons: List[str] = []
        if matched_skills:
            reasons.append(f"Matched {len(matched_skills)}/{max(len(req_skills), 1)} skills: {', '.join(matched_skills[:6])}")
        if proj_matches:
            reasons.append(f"Projects directly demonstrate {', '.join(proj_matches[:4])}")
        if role_pct >= 75:
            reasons.append(f"Strong alignment with target role ({job.get('role_category')})")
        if loc_pct >= 85:
            reasons.append(f"Matches preferred location ({job.get('location')})")

        prep: List[str] = []
        if missing_skills:
            prep.append(f"Review fundamentals and build a mini-artifact using: {', '.join(missing_skills[:4])}")
        if role_pct >= 75 and matched_skills:
            prep.append(f"Highlight {matched_skills[0]} implementation metrics from your projects in your cover note.")
        if elig_concerns:
            prep.append("Confirm graduation batch eligibility on the official careers page before applying.")
        if not prep:
            prep.append("Prepare concise walkthroughs of your architecture choices and system tradeoffs.")

        if total_score >= 75 and not job.get("is_suspicious") and job.get("verification_status") != "Expired":
            priority = "High"
        elif total_score >= 52 and not job.get("is_suspicious"):
            priority = "Medium"
        else:
            priority = "Low"

        return {
            "job_id": job["id"],
            "total_score": total_score,
            "skill_score": round(skill_pct, 2),
            "project_score": round(proj_pct, 2),
            "role_score": round(role_pct, 2),
            "eligibility_score": round(elig_pct, 2),
            "location_score": round(loc_pct, 2),
            "weights_used": weights,
            "match_reasons": reasons,
            "missing_skills": missing_skills,
            "eligibility_concerns": elig_concerns,
            "recommended_prep": prep,
            "priority": priority,
            "disclaimer": "Alignment score only; does not represent hiring probability.",
        }

    def _execute(
        self,
        profile: Dict[str, Any],
        resume_vector: List[float],
        jobs: List[Dict[str, Any]],
        custom_weights: Optional[Dict[str, float]] = None,
    ) -> AgentResult:
        weights = self._normalize_weights(custom_weights)
        logs = [structured_log("matching_started", jobs_count=len(jobs), weights=weights)]
        matches = [self._score_single_job(profile, resume_vector, j, weights) for j in jobs]
        matches.sort(key=lambda m: m["total_score"], reverse=True)
        logs.append(structured_log("matching_completed", matches_count=len(matches)))
        return AgentResult(
            agent_name=self.agent_name,
            status="success",
            data={"matches": matches, "weights_used": weights},
            logs=logs,
            source_references=[j.get("source_url", "") for j in jobs[:10] if j.get("source_url")],
        )
