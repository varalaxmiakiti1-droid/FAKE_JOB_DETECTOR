
"""Job analysis page."""

import streamlit as st

from auth.authentication import require_login
from agents.graph import run_analysis
from utils.helpers import go
from utils.validators import (
    EMPLOYMENT_TYPES,
    validate_job_form
)


def render() -> None:
    """Render the job analysis form."""

    user = require_login()

    st.title("🔍 Fake Job Analysis")

    st.write(
        "Enter job details below to check for possible scam warning signs."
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

        job_description = st.text_area(
            "Job Description",
            height=200,
            placeholder="Paste the complete job description here"
        )

        col1, col2 = st.columns(2)

        with col1:
            salary = st.text_input(
                "Salary Details",
                placeholder="Example: 4 LPA"
            )

            experience = st.text_input(
                "Experience Required",
                placeholder="Example: 0-2 years"
            )

            location = st.text_input(
                "Job Location",
                placeholder="Example: Hyderabad"
            )

        with col2:
            employment_type = st.selectbox(
                "Employment Type",
                EMPLOYMENT_TYPES
            )

            website = st.text_input(
                "Company Website",
                placeholder="https://example.com"
            )

            company_email = st.text_input(
                "Company Email",
                placeholder="hr@example.com"
            )

        submitted = st.form_submit_button(
            "Analyze Job",
            type="primary",
            use_container_width=True
        )

    if submitted:

        job_data = {
            "company_name": company_name,
            "job_title": job_title,
            "job_description": job_description,
            "salary": salary,
            "experience": experience,
            "location": location,
            "employment_type": employment_type,
            "website": website,
            "company_email": company_email
        }

        cleaned_data, errors = validate_job_form(job_data)

        if errors:
            for error in errors.values():
                st.error(error)

            return

        try:
            with st.spinner(
                "Analyzing job details. Please wait..."
            ):
                report = run_analysis(
                    cleaned_data,
                    user["id"]
                )

            if report:
                st.success("Job analysis completed successfully!")

                st.session_state["latest_report"] = report

                go("results")

            else:
                st.error(
                    "Analysis could not be completed. Please try again."
                )

        except Exception as exc:
            st.error(
                "An error occurred while analyzing the job."
            )
            st.exception(exc)

    st.divider()

    if st.button("Back to Home"):
        go("home")
