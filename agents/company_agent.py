
"""Company verification agent - checks company-related signals."""

import logging
from typing import Any, Dict
from urllib.parse import urlparse

from agents.state import JobState
from utils.helpers import safe_node
from utils.validators import is_valid_email, normalize_url


logger = logging.getLogger(__name__)


FREE_EMAIL_PROVIDERS = {
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "proton.me",
    "protonmail.com",
    "icloud.com"
}


@safe_node(
    "Company Verification",
    lambda exc: {
        "company_result": {
            "verified": False,
            "status": "Verification unavailable",
            "checks": [],
            "warnings": [
                "Company checks could not be completed."
            ]
        }
    }
)
def company_verification_agent(
    state: JobState
) -> Dict[str, Any]:
    """Evaluate basic company website and email signals."""

    job = state.get("job", {})

    company_name = str(
        job.get("company_name", "")
    ).strip()

    website = str(
        job.get("website", "")
    ).strip()

    email = str(
        job.get("company_email", "")
    ).strip()

    checks = []
    warnings = []

    website_domain = ""
    email_domain = ""

    # Company name check
    if company_name:
        checks.append("Company name was provided.")
    else:
        warnings.append("Company name is missing.")

    # Website checks
    normalized_website = normalize_url(website)

    if website:
        if normalized_website:
            try:
                parsed = urlparse(normalized_website)

                website_domain = (
                    parsed.hostname or ""
                ).lower().removeprefix("www.")

                if website_domain:
                    checks.append(
                        "Company website URL format is valid."
                    )
                else:
                    warnings.append(
                        "Company website domain is invalid."
                    )

            except ValueError:
                warnings.append(
                    "Company website could not be parsed."
                )
        else:
            warnings.append(
                "Company website URL format is invalid."
            )
    else:
        warnings.append(
            "Company website was not provided."
        )

    # Email checks
    if email:
        if is_valid_email(email):
            email_domain = email.rsplit(
                "@", 1
            )[-1].lower()

            checks.append(
                "Company email format is valid."
            )

            if email_domain in FREE_EMAIL_PROVIDERS:
                warnings.append(
                    "A free email provider is being used."
                )

            if website_domain:
                if email_domain == website_domain:
                    checks.append(
                        "Email domain matches website domain."
                    )
                else:
                    warnings.append(
                        "Email domain does not match website domain."
                    )

        else:
            warnings.append(
                "Company email format is invalid."
            )
    else:
        warnings.append(
            "Company email was not provided."
        )

    # Final result
    result = {
        "company_name": company_name,
        "website_provided": bool(website),
        "email_provided": bool(email),
        "website_domain": website_domain,
        "email_domain": email_domain,
        "verified": False,
        "checks": checks,
        "warnings": warnings,
        "status": (
            "Basic company checks completed. "
            "Independent verification is still required."
        ),
        "summary": (
            f"Completed {len(checks)} basic checks "
            f"and identified {len(warnings)} warning signals."
        )
    }

    logger.info(
        "Company checks completed for %s",
        company_name
    )

    return {
        "company_result": result
    }
