
import streamlit as st
import logging

from agents.graph import run_analysis
from utils.helpers import go

logger = logging.getLogger(__name__)


def job_analysis(user, cleaned):

    st.title("Fake Job Analysis")
    st.write(
        "Analyze job information and identify possible fraudulent job postings."
    )

    if not user:
        st.error("Please login first.")
        return

    if not cleaned:
        st.warning("Please enter job details before starting analysis.")
        return

    try:
        with st.spinner(
            "Running AI agents: Extraction, ML prediction, "
            "Company verification, Fraud detection and Risk assessment..."
        ):
            report = run_analysis(user["id"], cleaned)

    except Exception:
        logger.exception("Job analysis failed")
        st.error(
            "Something went wrong during job analysis. Please try again."
        )
        return

    if not isinstance(report, dict):
        st.error("Invalid analysis result received.")
        return

    if report.get("error"):
        st.error(report["error"])
        return

    if not report:
        st.error("The analysis could not be completed.")
        return

    st.session_state["last_report"] = report

    st.success("Job analysis completed successfully!")

    st.subheader("Analysis Summary")

    st.json(report)

    if st.button("View Detailed Results"):
        go("results")


def render(user, cleaned):
    job_analysis(user, cleaned)
