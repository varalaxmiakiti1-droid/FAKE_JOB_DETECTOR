
"""Common helpers for Fake Job Detector."""

import logging
import streamlit as st
from functools import wraps


logger = logging.getLogger(__name__)


# Severity icons
SEVERITY_ICON = {
    "Critical": "🔴",
    "High": "🟠",
    "Medium": "🟡",
    "Low": "🟢",
    "Unknown": "⚪"
}


# Severity colors
SEVERITY_COLOR = {
    "Critical": "#dc2626",
    "High": "#ea580c",
    "Medium": "#eab308",
    "Low": "#16a34a",
    "Unknown": "#64748b"
}


# Status icons
STATUS_ICON = {
    "Genuine": "✅",
    "Suspicious": "⚠️",
    "Fake": "🚨",
    "Unknown": "❔"
}


def setup_logging():
    """Configure application logging."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    return logging.getLogger("FakeJobDetector")


def get_severity_icon(severity):
    """Return icon based on severity."""

    return SEVERITY_ICON.get(
        str(severity).title(),
        "⚪"
    )


def get_severity_color(severity):
    """Return color based on severity."""

    return SEVERITY_COLOR.get(
        str(severity).title(),
        "#64748b"
    )


def get_status_icon(status):
    """Return icon based on job status."""

    return STATUS_ICON.get(
        str(status).title(),
        "❔"
    )


def safe_node(node_name, fallback):
    """Protect a LangGraph node from unexpected exceptions."""

    def decorator(func):

        @wraps(func)
        def wrapper(state):

            try:
                return func(state)

            except Exception as exc:
                logger.exception(
                    "%s node failed",
                    node_name
                )

                if callable(fallback):
                    return fallback(exc)

                return fallback

        return wrapper

    return decorator


def go(page: str) -> None:
    """Navigate to another Streamlit page."""

    st.session_state["_goto"] = page
    st.rerun()
