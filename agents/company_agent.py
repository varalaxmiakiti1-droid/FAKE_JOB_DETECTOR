
"""Company verification agent - performs basic company detail checks."""

import logging
from typing import Any, Dict
from urllib.parse import urlparse

from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node("Company Verification", lambda exc: {
    "company_result": {
        "verified": False,
        "status": "Verification unavailable",
        "checks": [],
        "warnings": ["Company verification could not be completed."]
    }
})
def company_verification_agent(state: JobState) -> Dict[str, Any]:

    job = state.get("job", {})

    company_name = job.get("company_name", "").strip()
    website = job.get("website", "").strip()
    email = job.get("company_email", "").strip()

    checks = []
    warnings = []

    website_domain = ""
    email_domain = ""

    # Check website format
    if website:
        try:
            parsed = urlparse(website)

            if (
                parsed.scheme in ("http", "https")
                and parsed.hostname
            ):
                website_domain = parsed.hostname.lower().removeprefix("www.")
                checks.append("Website URL format is valid.")
            else:
                warnings.append("Website URL format is invalid.")

        except ValueError:
            warnings.append("Website URL could not be parsed.")
    else:
        warnings.append("Company website was not provided.")

    # Check email format and domain
    if email:
        if "@" in email:
            email_domain = email.rsplit("@", 1)[-1].lower()

            if "." not in email_domain or not email_domain:
                warnings.append("Company email domain appears invalid.")

            elif website_domain and email_domain == website_domain:
                checks.append("Email domain matches website domain.")

            elif website_domain:
                warnings.append(
                    "Email domain does not match the company website."
                )

            else:
                checks.append("Company email address was provided.")
        else:
            warnings.append("Company email format is invalid.")
    else:
        warnings.append("Company email was not provided.")

    result = {
        "company_name": company_name,
        "website_provided": bool(website),
        "email_provided": bool(email),
        "verified": False,
        "checks": checks,
        "warnings": warnings,
        "status": "Basic checks completed. Independent verification is required."
    }

    return {"company_result": result}
