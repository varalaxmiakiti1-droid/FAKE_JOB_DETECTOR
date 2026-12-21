
"""Job information extraction and validation agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node
from utils.validators import validate_job_form


logger = logging.getLogger(__name__)


@safe_node(
    "Job Extraction",
    lambda exc: {
        "fatal_error": "Unable to process job details.",
        "errors": ["Job extraction failed."]
    }
)
def extraction_agent(state: JobState) -> Dict[str, Any]:
    """Extract, clean, and validate submitted job information."""

    raw_input = state.get("raw_input", {})

    if not isinstance(raw_input, dict):
        return {
            "fatal_error": "Invalid job details provided.",
            "errors": [
                "Job details must be submitted in the correct format."
            ]
        }

    cleaned, errors = validate_job_form(raw_input)

    if errors:
        logger.warning(
            "Job validation failed: %s",
            list(errors.keys())
        )

        return {
            "fatal_error": "Invalid job details provided.",
            "errors": list(errors.values())
        }

    required_fields = [
        "company_name",
        "job_title",
        "job_description",
        "employment_type",
        "location"
    ]

    missing_fields = [
        field
        for field in required_fields
        if not cleaned.get(field)
    ]

    if missing_fields:
        return {
            "fatal_error": (
                "Some required job details are missing."
            ),
            "errors": [
                f"Missing required field: {field}"
                for field in missing_fields
            ]
        }

    logger.info(
        "Job details extracted successfully for user ID %s",
        state.get("user_id")
    )

    return {
        "job": cleaned,
        "errors": state.get("errors", [])
    }
