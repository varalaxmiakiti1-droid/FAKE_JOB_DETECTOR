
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
        "status": "Verification unavailable"
    }
})
def company_verification_agent(state: JobState) -> Dict[str, Any]:
    """Perform basic company website and email consistency checks."""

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

    if website:
        try:
            parsed = urlparse(website)

            if parsed.scheme in ("http", "https") and parsed.hostname:
                result["checks"].append("Website URL format is valid.")
            else:
                result["warnings"].append("Website URL format is invalid.")

        except Exception:
            result["warnings"].append("Website could not be checked.")

    else:
        result["warnings"].append("Company website was not provided.")

    if email:
        domain = email.split("@")[-1].lower()

        if website:
            website_domain = (urlparse(website).hostname or "").lower()
            website_domain = website_domain.removeprefix("www.")

            if domain == website_domain:
                result["checks"].append("Email domain matches website domain.")
            else:
                result["warnings"].append(
                    "Email domain does not match the company website."
                )
        else:
            result["checks"].append("Company email was provided.")

    else:
        result["warnings"].append("Company email was not provided.")

    result["status"] = "Basic checks completed. Independent verification required."

    return {
        "company_result": result
    }
