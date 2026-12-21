
"""Fake Job Offer Detector - Job Analysis Page."""

import streamlit as st
import logging

from agents.graph import run_analysis
from auth.authentication import current_user
from utils.helpers import go

logger = logging.getLogger(__name__)


def analyze_job(user, cleaned):

    if not user:
        st.error("Please login first.")
        return

    if not cleaned:
        st.warning("Please enter job details first.")
        return

    try:
        with st.spinner(
            "Running AI Agents: Extraction → ML Prediction → "
            "Company Verification → Fraud Detection → "
            "Risk Assessment → Final Decision..."
        ):

            report = run_analysis(
                user["id"],
                cleaned
            )

        if not report:
            st.error("Analysis could not be completed.")
            return

        if report.get("error"):
            st.error(report["error"])
            return

        st.session_state["last_report"] = report

        st.success("Job analysis completed successfully!")

        st.subheader("Analysis Summary")
        st.json(report)

        if st.button("View Results", type="primary"):
            go("results")

    except Exception:
        logger.exception("Job analysis failed")
        st.error(
            "Something went wrong during job analysis. "
            "Please try again."
        )


def render():

    st.title("🛡️ Fake Job Detector")
    st.subheader("AI Powered Job Analysis")

    user = current_user()

    if not user:
        st.warning("Please login first to analyse a job.")
        return

    st.write(
        "Enter the job details below to check "
        "whether the job offer is genuine or fake."
    )

    with st.form("job_analysis_form"):

        company_name = st.text_input(
            "Company Name",
            placeholder="Enter company name"
        )

        job_title = st.text_input(
            "Job Title",
            placeholder="Enter job title"
        )

        website = st.text_input(
            "Company Website",
            placeholder="https://example.com"
        )

        company_email = st.text_input(
            "Company Email",
            placeholder="hr@example.com"
        )

        location = st.text_input(
            "Job Location",
            placeholder="Enter job location"
        )

        salary = st.text_input(
            "Salary",
            placeholder="Enter offered salary"
        )

        employment_type = st.selectbox(
            "Employment Type",
            [
                "Full-time",
                "Part-time",
                "Contract",
                "Internship",
                "Freelance",
                "Temporary",
                "Other"
            ]
        )

        description = st.text_area(
            "Job Description",
            placeholder="Paste complete job description here...",
            height=200
        )

        submitted = st.form_submit_button(
            "🔍 Analyze Job",
            type="primary",
            use_container_width=True
        )

    if submitted:

        if not company_name.strip():
            st.error("Please enter company name.")

        elif not job_title.strip():
            st.error("Please enter job title.")

        elif not description.strip():
            st.error("Please enter job description.")

        else:

            cleaned = {
                "company_name": company_name.strip(),
                "job_title": job_title.strip(),
                "website": website.strip(),
                "company_email": company_email.strip(),
                "location": location.strip(),
                "salary": salary.strip(),
                "employment_type": employment_type,
                "description": description.strip()
            }

            analyze_job(user, cleaned)


def job_analysis(user, cleaned):
    analyze_job(user, cleaned)
