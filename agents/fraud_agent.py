
"""Fraud indicator detection agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node("Fraud Detection", lambda exc: {
    "fraud_result": {
        "indicators": [],
        "risk_level": "Unknown",
        "indicator_count": 0
    }
})
def fraud_detection_agent(state: JobState) -> Dict[str, Any]:

    job = state.get("job", {})

    description = job.get("job_description", "").lower()
    salary = job.get("salary", "").lower()
    email = job.get("company_email", "").lower()
    website = job.get("website", "").lower()

    indicators = []

    def add_indicator(severity, title, explanation, evidence, category):
        indicators.append({
            "severity": severity,
            "title": title,
            "explanation": explanation,
            "evidence": evidence,
            "category": category
        })

    # Suspicious payment requests
    payment_phrases = [
        "pay registration fee",
        "pay application fee",
        "upfront payment",
        "send money",
        "training fee",
        "security deposit",
        "processing fee"
    ]

    for phrase in payment_phrases:
        if phrase in description:
            add_indicator(
                "Critical",
                "Possible payment request",
                "The job description mentions a payment-related request.",
                phrase,
                "Payment"
            )

    # Unrealistic job promises
    promise_phrases = [
        "guaranteed job",
        "no interview required",
        "earn money instantly",
        "100% placement guarantee"
    ]

    for phrase in promise_phrases:
        if phrase in description:
            add_indicator(
                "High",
                "Unrealistic job promise",
                "The posting contains a promise that should be independently verified.",
                phrase,
                "Job promise"
            )

    # Personal email provider
    personal_domains = [
        "gmail.com",
        "yahoo.com",
        "outlook.com",
        "hotmail.com"
    ]

    email_domain = email.rsplit("@", 1)[-1] if "@" in email else ""

    if email_domain in personal_domains:
        add_indicator(
            "Medium",
            "Personal email address",
            "A personal email provider is used instead of a company domain.",
            email_domain,
            "Contact details"
        )

    # Missing company website
    if not website:
        add_indicator(
            "Low",
            "Company website not provided",
            "The posting does not include a company website.",
            "No website supplied",
            "Company details"
        )

    # Salary claims needing verification
    if "unlimited" in salary or "guaranteed" in salary:
        add_indicator(
            "Medium",
            "Unclear salary information",
            "The salary details contain wording that needs clarification.",
            salary,
            "Salary"
        )

    if any(item["severity"] in ("Critical", "High") for item in indicators):
        risk_level = "High"
    elif indicators:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return {
        "fraud_result": {
            "indicators": indicators,
            "risk_level": risk_level,
            "indicator_count": len(indicators)
        }
    }
