
"""Input validation and sanitization helpers."""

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


def clean_text(value, max_length=5000):
    """Remove unsafe control characters and limit text length."""

    if not isinstance(value, str):
        return ""

    value = re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]",
        "",
        value
    )

    return value.strip()[:max_length]


def normalize_url(url):
    """Validate and normalize a website URL."""

    if not url:
        return ""

    url = clean_text(url, 300)

    if not url:
        return ""

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        parsed = urlparse(url)

        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or "." not in parsed.hostname
            or any(char.isspace() for char in url)
        ):
            return ""

        return url

    except ValueError:
        return ""


def is_valid_email(email):
    """Check whether an email address has a valid format."""

    if not isinstance(email, str) or not email:
        return False

    pattern = r"^[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}$"

    return bool(re.fullmatch(pattern, email.strip()))


def validate_name(name):
    """Validate user's name."""

    name = clean_text(name, 100)

    return len(name) >= 2


def validate_password(password):
    """Check minimum password length."""

    return isinstance(password, str) and len(password) >= 8


def validate_job_form(data):
    """Validate and clean job information."""

    if not isinstance(data, dict):
        return {}, {"form": "Invalid job form data."}

    cleaned = {}
    errors = {}

    required_fields = {
        "company_name": "Company name",
        "job_title": "Job title",
        "job_description": "Job description",
        "employment_type": "Employment type",
        "location": "Job location"
    }

    for field, label in required_fields.items():
        cleaned[field] = clean_text(data.get(field, ""), 10000)

        if not cleaned[field]:
            errors[field] = f"{label} is required."

    optional_fields = [
        "salary",
        "experience",
        "website",
        "company_email"
    ]

    for field in optional_fields:
        cleaned[field] = clean_text(data.get(field, ""), 500)

    if len(cleaned["company_name"]) > 120:
        errors["company_name"] = "Company name is too long."

    if len(cleaned["job_title"]) > 120:
        errors["job_title"] = "Job title is too long."

    if len(cleaned["job_description"]) > 10000:
        errors["job_description"] = "Job description is too long."

    if cleaned["employment_type"] not in EMPLOYMENT_TYPES:
        errors["employment_type"] = "Invalid employment type."

    if cleaned["website"]:
        normalized = normalize_url(cleaned["website"])

        if not normalized:
            errors["website"] = "Invalid website URL."
        else:
            cleaned["website"] = normalized

    if (
        cleaned["company_email"]
        and not is_valid_email(cleaned["company_email"])
    ):
        errors["company_email"] = "Invalid company email."

    return cleaned, errors
