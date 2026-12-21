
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
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
    return logging.getLogger("FakeJobDetector")


def get_severity_icon(severity):
    return SEVERITY_ICON.get(str(severity).title(), "⚪")


def get_severity_color(severity):
    return SEVERITY_COLOR.get(str(severity).title(), "#64748b")


def get_status_icon(status):
    return STATUS_ICON.get(str(status).title(), "❔")


def safe_node(node_name, fallback):
    """Protect a LangGraph node from unexpected exceptions."""

    def decorator(func):

        @wraps(func)
        def wrapper(state):
            try:
                return func(state)

            except Exception:
                logger.exception("%s node failed", node_name)

                if callable(fallback):
                    return fallback(Exception(node_name))

                return fallback

        return wrapper

    return decorator


# Navigation helper
def go(page: str) -> None:
    st.session_state["_goto"] = page
    st.rerun()
