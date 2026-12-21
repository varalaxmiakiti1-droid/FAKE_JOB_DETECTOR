
"""Company verification agent."""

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
        "warnings": ["Company verification failed."]
    }
})
def company_verification_agent(state: JobState) -> Dict[str, Any]:

    job = state.get("job", {})

    company = job.get("company_name", "").strip()
    website = job.get("website", "").strip()
    email = job.get("company_email", "").strip()

    result = {
        "company_name": company,
        "website_provided": bool(website),
        "email_provided": bool(email),
        "verified": False,
        "checks": [],
        "warnings": []
    }

    website_domain = ""

    if website:
        try:
            parsed = urlparse(website)

            if parsed.scheme in ("http", "https") and parsed.hostname:
                website_domain = parsed.hostname.lower().removeprefix("www.")
                result["checks"].append("Website URL format is valid.")
            else:
                result["warnings"].append("Website URL format is invalid.")

        except ValueError:
            result["warnings"].append("Website could not be checked.")

    else:
        result["warnings"].append("Company website was not provided.")

    if email and "@" in email:
        email_domain = email.rsplit("@", 1)[-1].lower()

        if website_domain and email_domain == website_domain:
            result["checks"].append(
                "Email domain matches website domain."
            )
        elif website_domain:
            result["warnings"].append(
                "Email domain does not match the company website."
            )
        else:
            result["checks"].append("Company email was provided.")

    elif email:
        result["warnings"].append("Company email format needs checking.")
    else:
        result["warnings"].append("Company email was not provided.")

    result["status"] = (
        "Basic checks completed. Independent verification is required."
    )

    return {"company_result": result}
