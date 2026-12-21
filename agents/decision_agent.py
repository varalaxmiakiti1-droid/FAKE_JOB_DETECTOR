
"""Final decision agent - builds the complete results report."""

import logging
from typing import Any, Dict

import config
from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


def _classification(fake_score: float, risk_score: float):
    """Classify a job using configured thresholds."""

    if (
        fake_score >= config.ML_FAKE_THRESHOLD
        or risk_score >= config.RISK_HIGH_MIN
    ):
        return (
            "Fake",
            "High-risk indicators require independent verification."
        )

    if (
        fake_score >= config.SUSPICIOUS_ML_MIN
        or risk_score >= config.RISK_MEDIUM_MIN
    ):
        return (
            "Suspicious",
            "Some details need further verification."
        )

    return (
        "Genuine",
        "No major warning signs were detected by the available checks."
    )


@safe_node(
    "Final Decision",
    lambda exc: {
        "fatal_error": "Final decision could not be generated."
    }
)
def final_decision_agent(state: JobState) -> Dict[str, Any]:

    job = state.get("job") or {}
    ml_source = state.get("ml_result") or {}
    company_source = state.get("company_result") or {}
    fraud_source = state.get("fraud_result") or {}
    risk_source = state.get("risk_result") or {}

    # 1. Process ML result
    prediction = ml_source.get("prediction", "Unavailable")
    ml_available = bool(ml_source.get("available", False))
    confidence = ml_source.get("confidence")

    fake_score = 0.0

    if isinstance(prediction, (int, float)):
        fake_score = max(0.0, min(float(prediction), 1.0))
        label = (
            "Fake"
            if fake_score >= config.ML_FAKE_THRESHOLD
            else "Genuine"
        )

    elif isinstance(prediction, str):
        normalized = prediction.strip().lower()

        if normalized in ("fake", "fraudulent"):
            label = "Fake"
            fake_score = 1.0

        elif normalized in ("genuine", "real", "legitimate"):
            label = "Genuine"
            fake_score = 0.0

        else:
            label = "Unavailable"
            ml_available = False

    else:
        label = "Unavailable"
        ml_available = False

    ml = {
        "available": ml_available,
        "label": label,
        "prediction": prediction,
        "confidence": confidence,
        "fake_score": fake_score,
        "model_name": ml_source.get(
            "model_name",
            "Configured ML model" if ml_available else "Not configured"
        ),
        "top_terms": ml_source.get("top_terms", []),
        "message": ml_source.get(
            "message",
            "ML prediction completed."
            if ml_available
            else "ML model is unavailable. Other checks are used."
        )
    }

    # 2. Process company verification
    warnings = company_source.get("warnings") or []
    checks = company_source.get("checks") or []

    company = {
        "status": company_source.get(
            "status",
            "Verification unavailable"
        ),
        "summary": (
            "Basic website and email checks were performed. "
            "These checks do not independently prove company legitimacy."
        ),
        "signals": [
            {
                "status": "ok",
                "signal": "Company detail check",
                "detail": item
            }
            for item in checks
        ] + [
            {
                "status": "warn",
                "signal": "Verification warning",
                "detail": item
            }
            for item in warnings
        ]
    }

    # 3. Process fraud indicators
    raw_indicators = fraud_source.get("indicators") or []
    indicators = []

    for item in raw_indicators:
        if isinstance(item, dict):
            indicators.append(item)
        else:
            indicators.append({
                "severity": "Medium",
                "title": "Potential warning sign",
                "explanation": str(item),
                "evidence": str(item),
                "category": "Job posting"
            })

    # 4. Use the risk score calculated by risk_agent
    risk_score = risk_source.get("score")

    if not isinstance(risk_score, (int, float)):
        # Fallback uses the same formula as risk_agent.
        fraud_points = min(
            len(indicators) * 8,
            config.FRAUD_CAP
        )

        company_points = min(
            len(warnings) * 5,
            config.COMPANY_WEIGHT
        )

        ml_points = config.ML_WEIGHT * fake_score

        risk_score = fraud_points + company_points + ml_points

    risk_score = round(
        max(0.0, min(float(risk_score), 100.0)),
        2
    )

    # 5. Determine risk level from the final score
    if risk_score >= config.RISK_HIGH_MIN:
        risk_level = "High"

    elif risk_score >= config.RISK_MEDIUM_MIN:
        risk_level = "Medium"

    else:
        risk_level = "Low"

    # 6. Final classification
    classification, classification_rule = _classification(
        fake_score,
        risk_score
    )

    # 7. Build reasons
    reasons = list(risk_source.get("reasons") or [])

    if warnings:
        reasons.append(
            "Company details need independent verification."
        )

    if indicators:
        reasons.append(
            "Potential fraud indicators were found in the posting."
        )

    if not ml_available:
        reasons.append(
            "ML prediction is unavailable; assessment is limited."
        )

    # Remove duplicate reasons
    reasons = list(dict.fromkeys(reasons))

    if not reasons:
        reasons.append(
            "No major warning signs were detected by the available checks."
        )

    # 8. Recommendations
    recommendations = [
        "Verify the company using its independently located official website.",
        "Contact the company through contact details published on its official website.",
        "Never pay money to obtain a job or interview.",
        "Do not share sensitive personal or financial information with unverified recruiters."
    ]

    # 9. Risk score breakdown
    breakdown = {
        "ml_contribution": round(
            config.ML_WEIGHT * fake_score, 2
        ),
        "company_contribution": round(
            min(len(warnings) * 5, config.COMPANY_WEIGHT),
            2
        ),
        "fraud_contribution": round(
            min(len(indicators) * 8, config.FRAUD_CAP),
            2
        )
    }

    # 10. Explanation
    narrative = (
        f"The job posting received a risk score of {risk_score}/100 "
        f"and was classified as {classification}. "
        "This is an automated screening result, not proof of fraud."
    )

    # 11. Complete report
    report = {
        "job": job,
        "company_name": job.get("company_name", ""),
        "job_title": job.get("job_title", ""),
        "classification": classification,
        "classification_rule": classification_rule,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "ml": ml,
        "company": company,
        "indicators": indicators,
        "reasons": reasons,
        "narrative": narrative,
        "breakdown": breakdown,
        "breakdown_notes": [
            "Scores are rule-based screening estimates.",
            "An automated result cannot independently confirm fraud."
        ],
        "recommendations": recommendations,
        "disclaimer": (
            "This tool provides preliminary screening only. "
            "A suspicious classification does not prove that a job is fake."
        ),
        "errors": state.get("errors", []),
        "saved": False
    }

    decision = {
        "decision": classification,
        "risk_level": risk_level
    }

    logger.info(
        "Final decision completed: classification=%s, risk_score=%s",
        classification,
        risk_score
    )

    return {
        "decision": decision,
        "report": report
    }
