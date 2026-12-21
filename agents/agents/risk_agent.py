
"""Risk assessment agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node("Risk Assessment", lambda exc: {
    "risk_result": {
        "score": 50,
        "level": "Unknown",
        "reasons": []
    }
})
def risk_assessment_agent(state: JobState) -> Dict[str, Any]:
    """Calculate a preliminary job posting risk score."""

    fraud = state.get("fraud_result", {})
    company = state.get("company_result", {})
    ml = state.get("ml_result", {})

    score = 0
    reasons = []

    indicators = fraud.get("indicators", [])

    score += min(len(indicators) * 15, 60)

    if indicators:
        reasons.append("Potential fraud indicators were detected.")

    if company.get("warnings"):
        score += min(len(company["warnings"]) * 10, 20)
        reasons.append("Company details need further verification.")

    if not ml.get("available"):
        reasons.append("ML prediction is unavailable; assessment is limited.")

    score = min(score, 100)

    if score >= 60:
        level = "High"
    elif score >= 30:
        level = "Medium"
    else:
        level = "Low"

    return {
        "risk_result": {
            "score": score,
            "level": level,
            "reasons": reasons
        }
    }
