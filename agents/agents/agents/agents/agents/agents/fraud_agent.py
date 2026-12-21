
"""Fraud indicator detection agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node("Fraud Detection", lambda exc: {
    "fraud_result": {
        "indicators": [],
        "risk_level": "Unknown"
    }
})
def fraud_detection_agent(state: JobState) -> Dict[str, Any]:
    """Identify common warning signs in a job posting."""

    job = state.get("job", {})

    description = job.get("job_description", "").lower()
    salary = job.get("salary", "").lower()
    email = job.get("company_email", "").lower()

    indicators = []

    suspicious_phrases = [
        "pay registration fee",
        "pay application fee",
        "guaranteed job",
        "no interview required",
        "send money",
        "upfront payment",
        "training fee"
    ]

    for phrase in suspicious_phrases:
        if phrase in description:
            indicators.append(
                f"Potential warning sign: '{phrase}' mentioned."
            )

    if "gmail.com" in email or "yahoo.com" in email:
        indicators.append(
            "Personal email provider used instead of a company domain."
        )

    if any(word in salary for word in ["unlimited", "guaranteed"]):
        indicators.append(
            "Salary description may need additional verification."
        )

    risk_level = (
        "High" if len(indicators) >= 3
        else "Medium" if indicators
        else "Low"
    )

    return {
        "fraud_result": {
            "indicators": indicators,
            "risk_level": risk_level,
            "indicator_count": len(indicators)
        }
    }
