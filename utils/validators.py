
"""Input validation helpers for Fake Job Detector."""

import re
from urllib.parse import urlparse


EMPLOYMENT_TYPES = [
    "Full-time",
    "Part-time",
    "Contract",
    "Internship",
    "Freelance",
    "Temporary",
    "Other"
]


def is_valid_email(email):
    if not email:
        return False

    pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
    return bool(re.match(pattern, email.strip()))


def validate_name(name):
    if not name or not name.strip():
        return False

    return len(name.strip()) >= 2


def validate_password(password):
    if not password:
        return False

    return len(password) >= 8


def validate_job_form(data):
    """Validate and clean submitted job details."""

    cleaned = {}
    errors = {}

    if not isinstance(data, dict):
        return {}, {"form": "Invalid job form data."}

    # Required text fields
    required_fields = {
        "company_name": "Company name",
        "job_title": "Job title",
        "job_description": "Job description",
        "employment_type": "Employment type",
        "location": "Job location"
    }

    for field, label in required_fields.items():
        value = str(data.get(field, "") or "").strip()

        if not value:
            errors[field] = f"{label} is required."

        cleaned[field] = value

    # Optional fields
    optional_fields = [
        "salary",
        "experience",
        "website",
        "company_email"
    ]

    for field in optional_fields:
        cleaned[field] = str(data.get(field, "") or "").strip()

    # Length checks
    if len(cleaned["company_name"]) > 120:
        errors["company_name"] = "Company name is too long."

    if len(cleaned["job_title"]) > 120:
        errors["job_title"] = "Job title is too long."

    if len(cleaned["job_description"]) > 10000:
        errors["job_description"] = "Job description is too long."

    # Employment type
    if cleaned["employment_type"] and (
        cleaned["employment_type"] not in EMPLOYMENT_TYPES
    ):
        errors["employment_type"] = "Select a valid employment type."

    # Website validation
    website = cleaned["website"]

    if website:
        try:
            parsed = urlparse(website)

            if (
                parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or "." not in parsed.hostname
            ):
                errors["website"] = "Enter a valid company website URL."

        except ValueError:
            errors["website"] = "Enter a valid company website URL."

    # Company email validation
    email = cleaned["company_email"]

    if email and not is_valid_email(email):
        errors["company_email"] = "Enter a valid company email address."

    return cleaned, errors
