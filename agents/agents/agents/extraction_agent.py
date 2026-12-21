
"""Extract and validate job information."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node
from utils.validators import validate_job_form

logger = logging.getLogger(__name__)


@safe_node("Job Extraction", lambda exc: {
    "fatal_error": "Unable to process job details."
})
def extraction_agent(state: JobState) -> Dict[str, Any]:
    """Extract structured job information from submitted form data."""

    raw_input = state.get("raw_input", {})

    cleaned, errors = validate_job_form(raw_input)

    if errors:
        return {
            "fatal_error": "Invalid job details provided.",
            "errors": list(errors.values())
        }

    if not cleaned.get("job_description"):
        return {
            "fatal_error": "Job description is required."
        }

    return {
        "job": cleaned,
        "errors": state.get("errors", [])
    }
