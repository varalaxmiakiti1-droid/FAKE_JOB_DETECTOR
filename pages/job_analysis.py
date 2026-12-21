
import streamlit as st
import logging

from agents.graph import run_analysis
from utils.helpers import go

logger = logging.getLogger(__name__)


def job_analysis(user, cleaned):

    st.title("Fake Job Detector")
    st.subheader("AI Job Analysis")

    if not user:
        st.error("Please login first.")
        return

    if not cleaned:
        st.warning("Please enter job details first.")
        return

    if st.button("Analyze Job", type="primary"):

        try:
            with st.spinner(
                "Running AI agents: Extraction → ML → Company Verification → Fraud Detection → Risk Assessment → Final Decision..."
            ):
                report = run_analysis(user["id"], cleaned)

        except Exception:
            logger.exception("Job analysis failed")
            st.error(
                "Something went wrong during job analysis. Please try again."
            )
            return

        if not report:
            st.error("Analysis could not be completed.")
            return

        if report.get("error"):
            st.error(report["error"])
            return

        st.session_state["last_report"] = report

        st.success("Job analysis completed successfully!")

        go("results")

