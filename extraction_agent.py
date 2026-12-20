"""Agent 1 - Job Data Extraction: normalise inputs and pull out structured features."""
import re
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import parse_salary, safe_node

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_URL = re.compile(r"(?:https?://|www\.)[^\s<>\"')]+", re.I)
_PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().\-]{8,}\d)(?!\d)")
_ENTRY = re.compile(r"fresher|entry|no experience|not required|0\s*(?:-|to)\s*1|\b0\s*(?:years?|yrs?)\b|\bnone\b|\bany\b|trainee|intern", re.I)
_ENTRY_DESC = re.compile(r"no experience (?:is )?(?:needed|required|necessary)|freshers? (?:can apply|welcome|are welcome)|anyone can apply|no prior experience", re.I)


def _norm(value: Any) -> str:
    return re.sub(r"[ \t]+", " ", str(value or "")).strip()


@safe_node("Job Data Extraction", lambda exc: {"fatal_error": "Could not process the job details."})
def extraction_agent(state: JobState) -> Dict[str, Any]:
    raw = state.get("raw_input") or {}
    job = {k: _norm(raw.get(k)) for k in ("company_name", "job_title", "salary", "experience", "location",
                                           "website", "company_email", "employment_type")}
    job["job_description"] = re.sub(r"\n{3,}", "\n\n", str(raw.get("job_description") or "")).strip()
    job["company_email"] = job["company_email"].lower()

    if not (job["company_name"] and job["job_title"] and job["job_description"]):
        return {"fatal_error": "Company name, job title and job description are required."}

    desc = job["job_description"]
    job["description_emails"] = sorted({e.lower() for e in _EMAIL.findall(desc)})
    job["description_urls"] = sorted(set(_URL.findall(desc)))[:10]
    job["description_phones"] = len(_PHONE.findall(desc))
    job["word_count"] = len(desc.split())
    job["salary_info"] = parse_salary(job["salary"])
    job["entry_level"] = bool(_ENTRY.search(job["experience"]) or _ENTRY_DESC.search(desc)
                              or (not job["experience"] and bool(_ENTRY_DESC.search(desc))))
    # Text the ML model sees: mirrors the training text (title + description).
    job["model_text"] = f"{job['job_title']} {desc}"
    return {"job": job}
