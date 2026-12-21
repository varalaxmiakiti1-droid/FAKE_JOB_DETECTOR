
"""Fraud indicator detection agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node


logger = logging.getLogger(__name__)


@safe_node(
    "Fraud Detection",
    lambda exc: {
        "fraud_result": {
            "indicators": [],
            "risk_level": "Unknown",
            "indicator_count": 0
        }
    }
)
def fraud_detection_agent(
    state: JobState
) -> Dict[str, Any]:
    """Detect possible warning signs in job postings."""

    job = state.get("job", {})

    if not isinstance(job, dict):
        job = {}

    description = str(
        job.get("job_description", "")
    ).lower()

    salary = str(
        job.get("salary", "")
    ).lower()

    email = str(
        job.get("company_email", "")
    ).lower()

    website = str(
        job.get("website", "")
    ).lower()

    indicators = []
    detected = set()

    def add_indicator(
        severity,
        title,
        explanation,
        evidence,
        category
    ):
        """Add an indicator without duplicates."""

        key = (title, evidence)

        if key in detected:
            return

        detected.add(key)

        indicators.append({
            "severity": severity,
            "title": title,
            "explanation": explanation,
            "evidence": evidence,
            "category": category
        })

    # 1. Payment-related warning signs
    payment_phrases = [
        "registration fee",
        "application fee",
        "upfront payment",
        "send money",
        "training fee",
        "security deposit",
        "processing fee",
        "pay to get hired",
        "payment required",
        "deposit required"
    ]

    for phrase in payment_phrases:
        if phrase in description:
            add_indicator(
                "Critical",
                "Possible payment request",
                "The job description mentions a payment-related "
                "requirement. Legitimate hiring processes should "
                "be independently checked before making payments.",
                phrase,
                "Payment"
            )

    # 2. Unrealistic job promises
    promise_phrases = [
        "guaranteed job",
        "no interview required",
        "earn money instantly",
        "100% placement guarantee",
        "instant joining guaranteed",
        "no experience needed high salary"
    ]

    for phrase in promise_phrases:
        if phrase in description:
            add_indicator(
                "High",
                "Unrealistic job promise",
                "The posting contains a strong employment promise "
                "that should be independently verified.",
                phrase,
                "Job promise"
            )

    # 3. Urgency and pressure
    urgency_phrases = [
        "apply immediately",
        "limited vacancies",
        "urgent hiring",
        "only today",
        "act now",
        "immediate payment"
    ]

    for phrase in urgency_phrases:
        if phrase in description:
            add_indicator(
                "Medium",
                "Urgency or pressure language",
                "The posting uses urgency language that may pressure "
                "applicants into making quick decisions.",
                phrase,
                "Urgency"
            )

    # 4. Sensitive information requests
    sensitive_phrases = [
        "send your bank details",
        "share your otp",
        "provide your password",
        "send your credit card details",
        "share your aadhaar number",
        "share your pan details"
    ]

    for phrase in sensitive_phrases:
        if phrase in description:
            add_indicator(
                "Critical",
                "Sensitive information request",
                "The posting appears to request sensitive personal "
                "or financial information. Verify the request "
                "through an independent official channel.",
                phrase,
                "Personal information"
            )

    # 5. Messaging application contact
    messaging_phrases = [
        "contact us on whatsapp",
        "message us on telegram",
        "whatsapp interview",
        "telegram interview"
    ]

    for phrase in messaging_phrases:
        if phrase in description:
            add_indicator(
                "Medium",
                "Messaging-app recruitment",
                "The posting directs applicants to a messaging "
                "application. Independently verify the recruiter.",
                phrase,
                "Communication"
            )

    # 6. Personal email provider
    personal_domains = [
        "gmail.com",
        "yahoo.com",
        "outlook.com",
        "hotmail.com",
        "proton.me",
        "protonmail.com"
    ]

    email_domain = (
        email.rsplit("@", 1)[-1]
        if "@" in email else ""
    )

    if email_domain in personal_domains:
        add_indicator(
            "Medium",
            "Personal email address",
            "A personal email provider is used instead of "
            "a company-domain email address.",
            email_domain,
            "Contact details"
        )

    # 7. Missing website
    if not website:
        add_indicator(
            "Low",
            "Company website not provided",
            "The posting does not include a company website.",
            "No website supplied",
            "Company details"
        )

    # 8. Unclear salary claims
    if "unlimited" in salary or "guaranteed" in salary:
        add_indicator(
            "Medium",
            "Unclear salary information",
            "The salary details contain wording that needs "
            "additional clarification.",
            salary[:200],
            "Salary"
        )

    # 9. Vague job descriptions
    if len(description.strip()) < 80:
        add_indicator(
            "Low",
            "Very short job description",
            "The job description contains limited information "
            "about the role and responsibilities.",
            description[:200] or "Description missing",
            "Job details"
        )

    # Calculate indicator severity
    if any(
        item["severity"] in ("Critical", "High")
        for item in indicators
    ):
        risk_level = "High"

    elif any(
        item["severity"] == "Medium"
        for item in indicators
    ):
        risk_level = "Medium"

    elif indicators:
        risk_level = "Low"

    else:
        risk_level = "Low"

    result = {
        "indicators": indicators,
        "risk_level": risk_level,
        "indicator_count": len(indicators)
    }

    logger.info(
        "Fraud detection completed. Indicators found: %s",
        len(indicators)
    )

    return {
        "fraud_result": result
    }
