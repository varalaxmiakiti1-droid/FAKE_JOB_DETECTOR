
"""Final job analysis decision agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node("Final Decision", lambda exc: {
    "report": {
        "decision": "Unable to determine",
        "risk_level": "Unknown",
        "errors": ["Decision could not be generated."]
    }
})
def final_decision_agent(state: JobState) -> Dict[str, Any]:
    """Combine agent results into a final job analysis report."""

    job = state.get("job", {})
    company = state.get("company_result", {})
    ml = state.get("ml_result", {})
    fraud = state.get("fraud_result", {})
    risk = state.get("risk_result", {})

    score = risk.get("score", 0)
    level = risk.get("level", "Unknown")

    if level == "High":
        decision = "High Risk - Verify Before Applying"
    elif level == "Medium":
        decision = "Caution - Further Verification Required"
    else:
        decision = "No Major Warning Signs Detected"

    report = {
        "company_name": job.get("company_name", ""),
        "job_title": job.get("job_title", ""),
        "risk_score": score,
        "risk_level": level,
        "decision": decision,
        "ml": ml,
        "company_verification": company,
        "fraud_indicators": fraud.get("indicators", []),
        "risk_reasons": risk.get("reasons", []),
        "errors": state.get("errors", []),
        "saved": False
    }

    return {
        "decision": {
            "decision": decision,
            "risk_level": level
        },
        "report": report
    }
