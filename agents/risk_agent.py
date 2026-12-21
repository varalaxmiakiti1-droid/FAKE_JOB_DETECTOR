
"""Risk assessment agent."""

import logging
from typing import Any, Dict

import config
from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node("Risk Assessment", lambda exc: {
    "risk_result": {
        "score": 0,
        "level": "Unknown",
        "reasons": ["Risk assessment could not be completed."]
    }
})
def risk_assessment_agent(state: JobState) -> Dict[str, Any]:

    fraud = state.get("fraud_result", {})
    company = state.get("company_result", {})
    ml = state.get("ml_result", {})

    reasons = []
    score = 0

    # Fraud indicator contribution
    indicators = fraud.get("indicators", [])

    fraud_points = min(
        len(indicators) * 8,
        config.FRAUD_CAP
    )

    score += fraud_points

    if indicators:
        reasons.append(
            "Potential fraud indicators were detected in the job posting."
        )

    # Company verification contribution
    warnings = company.get("warnings", [])

    company_points = min(
        len(warnings) * 5,
        config.COMPANY_WEIGHT
    )

    score += company_points

    if warnings:
        reasons.append(
            "Company details require further verification."
        )

    # ML prediction contribution
    prediction = ml.get("prediction", "Unavailable")

    if isinstance(prediction, (int, float)):
        fake_score = max(0.0, min(float(prediction), 1.0))
        score += config.ML_WEIGHT * fake_score

        if fake_score >= config.SUSPICIOUS_ML_MIN:
            reasons.append(
                "The machine learning model detected possible suspicious patterns."
            )

    elif isinstance(prediction, str):
        if prediction.lower() in ("fake", "fraudulent"):
            score += config.ML_WEIGHT
            reasons.append(
                "The machine learning model classified the posting as potentially fake."
            )

        elif prediction.lower() in ("genuine", "real", "legitimate"):
            pass

        else:
            reasons.append(
                "ML prediction is unavailable; assessment is limited."
            )

    else:
        reasons.append(
            "ML prediction is unavailable; assessment is limited."
        )

    score = round(max(0, min(score, 100)), 2)

    if score >= config.RISK_HIGH_MIN:
        level = "High"
    elif score >= config.RISK_MEDIUM_MIN:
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
