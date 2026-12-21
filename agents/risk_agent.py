
"""Risk assessment agent."""

import logging
from typing import Any, Dict

import config
from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node(
    "Risk Assessment",
    lambda exc: {
        "risk_result": {
            "score": 0,
            "level": "Unknown",
            "reasons": [
                "Risk assessment could not be completed."
            ],
        }
    },
)
def risk_assessment_agent(state: JobState) -> Dict[str, Any]:

    fraud = state.get("fraud_result") or {}
    company = state.get("company_result") or {}
    ml = state.get("ml_result") or {}

    reasons = []
    score = 0.0

    # 1. Fraud indicators
    indicators = fraud.get("indicators") or []

    fraud_points = min(
        len(indicators) * 8,
        config.FRAUD_CAP,
    )

    score += fraud_points

    if indicators:
        reasons.append(
            f"{len(indicators)} potential fraud warning indicator(s) detected."
        )

    # 2. Company verification warnings
    warnings = company.get("warnings") or []

    company_points = min(
        len(warnings) * 5,
        config.COMPANY_WEIGHT,
    )

    score += company_points

    if warnings:
        reasons.append(
            "Company details require further verification."
        )

    # 3. Machine learning prediction
    prediction = ml.get("prediction", "Unavailable")

    if ml.get("available") is False:
        reasons.append(
            "ML model is unavailable; assessment uses other signals."
        )

    elif isinstance(prediction, (int, float)):
        fake_score = max(0.0, min(float(prediction), 1.0))

        score += config.ML_WEIGHT * fake_score

        if fake_score >= config.SUSPICIOUS_ML_MIN:
            reasons.append(
                "ML model detected possible suspicious patterns."
            )

    elif isinstance(prediction, str):

        prediction = prediction.strip().lower()

        if prediction in ("fake", "fraudulent"):
            score += config.ML_WEIGHT
            reasons.append(
                "ML model classified the posting as potentially fake."
            )

        elif prediction in ("genuine", "real", "legitimate"):
            reasons.append(
                "ML model classified the posting as potentially genuine."
            )

        else:
            reasons.append(
                "ML prediction is unavailable or inconclusive."
            )

    else:
        reasons.append(
            "ML prediction is unavailable or inconclusive."
        )

    # 4. Keep risk score between 0 and 100
    score = round(max(0.0, min(score, 100.0)), 2)

    # 5. Determine risk level
    if score >= config.RISK_HIGH_MIN:
        level = "High"

    elif score >= config.RISK_MEDIUM_MIN:
        level = "Medium"

    else:
        level = "Low"

    logger.info(
        "Risk assessment completed: score=%s, level=%s",
        score,
        level,
    )

    return {
        "risk_result": {
            "score": score,
            "level": level,
            "reasons": reasons,
        }
    }
