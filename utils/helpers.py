

import logging
import streamlit as st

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
    return SEVERITY_ICON.get(
        str(severity).title(), "⚪"
    )


def get_severity_color(severity):
    return SEVERITY_COLOR.get(
        str(severity).title(), "#64748b"
    )


def get_status_icon(status):
    return STATUS_ICON.get(
        str(status).title(), "❔"
    )


# Navigation helper
def go(page: str) -> None:
    st.session_state["_goto"] = page
    st.rerun()
