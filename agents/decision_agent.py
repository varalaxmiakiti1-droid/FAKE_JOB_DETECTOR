
"""Final decision agent - builds the complete results report."""

import logging
from typing import Any, Dict

import config
from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


def _classification(fake_score: float, risk_score: float) -> tuple[str, str]:
    """Classify a job using configured ML and risk thresholds."""

    if fake_score >= config.ML_FAKE_THRESHOLD or risk_score >= config.RISK_HIGH_MIN:
        return "Fake", "High-risk indicators require independent verification."

    if fake_score >= config.SUSPICIOUS_ML_MIN or risk_score >= config.RISK_MEDIUM_MIN:
        return "Suspicious", "Some details need further verification."

    return "Genuine", "No major warning signs were detected by the available checks."


@safe_node("Final Decision", lambda exc: {
    "fatal_error": "Final decision could not be generated."
})
def final_decision_agent(state: JobState) -> Dict[str, Any]:

    job = state.get("job", {})
    ml_source = state.get("ml_result", {})
    company_source = state.get("company_result", {})
    fraud_source = state.get("fraud_result", {})
    risk_source = state.get("risk_result", {})

    # ML result
    prediction = ml_source.get("prediction", "Unavailable")
    ml_available = ml_source.get("available", False)

    fake_score = 0.0
    confidence = ml_source.get("confidence")

    if isinstance(prediction, (int, float)):
        fake_score = max(0.0, min(float(prediction), 1.0))
        label = "Fake" if fake_score >= config.ML_FAKE_THRESHOLD else "Genuine"
    elif isinstance(prediction, str):
        label = prediction
        if prediction.lower() in ("fake", "fraudulent"):
            fake_score = 1.0
        elif prediction.lower() in ("genuine", "real", "legitimate"):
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
        "model_name": "Configured ML model" if ml_available else "Not configured",
        "top_terms": [],
        "message": (
            "ML prediction completed."
            if ml_available
            else "ML model is unavailable. Other checks are used."
        )
    }

    # Company verification
    warnings = company_source.get("warnings", [])
    checks = company_source.get("checks", [])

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

    company_risk = min(len(warnings) * 15, 100)

    # Fraud indicators
    raw_indicators = fraud_source.get("indicators", [])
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

    # Risk score
    fraud_points = sum(
        config.SEVERITY_POINTS.get(item.get("severity", "Medium"), 8)
        for item in indicators
    )
    fraud_points = min(fraud_points, config.FRAUD_CAP)

    risk_score = (
        config.ML_WEIGHT * fake_score
        + config.COMPANY_WEIGHT * (company_risk / 100)
        + fraud_points
    )
    risk_score = round(max(0, min(risk_score, 100)), 2)

    # Use the more cautious of the calculated and agent risk levels.
    agent_level = risk_source.get("level", "Low")

    if risk_score >= config.RISK_HIGH_MIN or agent_level == "High":
        risk_level = "High"
    elif risk_score >= config.RISK_MEDIUM_MIN or agent_level == "Medium":
        risk_level = "Medium"
    else:
        risk_level = "Low"

    classification, classification_rule = _classification(
        fake_score,
        risk_score
    )

    # Reasons and recommendations
    reasons = list(risk_source.get("reasons", []))

    if warnings:
        reasons.append("Company details need independent verification.")

    if indicators:
        reasons.append("Potential fraud indicators were found in the posting.")

    if not ml_available:
        reasons.append("ML prediction is unavailable; assessment is limited.")

    if not reasons:
        reasons.append("No major warning signs were detected by the available checks.")

    recommendations = [
        "Verify the company using its independently located official website.",
        "Contact the company through contact details published on its official website.",
        "Never pay money to obtain a job or interview.",
        "Do not share sensitive personal or financial information with unverified recruiters."
    ]

    narrative = (
        f"The job posting received a risk score of {risk_score}/100 "
        f"and was classified as {classification}. "
        "This is an automated screening result, not proof of fraud."
    )

    breakdown = {
        "ml_contribution": round(config.ML_WEIGHT * fake_score, 2),
        "company_contribution": round(
            config.COMPANY_WEIGHT * company_risk / 100, 2
        ),
        "fraud_contribution": round(fraud_points, 2)
    }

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

    return {
        "decision": decision,
        "report": report
    }
