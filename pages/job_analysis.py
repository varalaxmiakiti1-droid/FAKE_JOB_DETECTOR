"""Job analysis form -> runs the LangGraph workflow."""
import logging

import streamlit as st

from agents.graph import run_analysis
from auth.authentication import require_login
from utils.helpers import go
from utils.validators import EMPLOYMENT_TYPES, validate_job_form

logger = logging.getLogger(__name__)


def render() -> None:
    user = require_login()
    st.title("🔍 Analyze a Job Offer")
    st.caption("Fields marked * are required. Optional fields improve the company checks.")
    st.info("🔒 Don't paste your own personal data (ID numbers, bank details) into this form – it isn't needed.")

    with st.form("job_form"):
        c1, c2 = st.columns(2)
        company = c1.text_input("Company Name *", max_chars=120)
        title = c2.text_input("Job Title *", max_chars=120)
        description = st.text_area("Job Description *", height=240, max_chars=10_000,
                                   placeholder="Paste the full job posting or recruiter message here...")
        c3, c4, c5 = st.columns(3)
        salary = c3.text_input("Salary Range", max_chars=80, placeholder="e.g. $60,000–80,000 per year")
        experience = c4.text_input("Experience Required", max_chars=80, placeholder="e.g. 2+ years")
        emp_type = c5.selectbox("Employment Type *", EMPLOYMENT_TYPES)
        c6, c7, c8 = st.columns(3)
        location = c6.text_input("Job Location *", max_chars=120, placeholder="City, country or Remote")
        website = c7.text_input("Company Website", max_chars=300, placeholder="https://example.com")
        email = c8.text_input("Company Email", max_chars=254, placeholder="hr@example.com")
        submitted = st.form_submit_button("🔎 Analyze Job", type="primary")

    if not submitted:
        return
    cleaned, errors = validate_job_form({
        "company_name": company, "job_title": title, "job_description": description, "salary": salary,
        "experience": experience, "employment_type": emp_type, "location": location,
        "website": website, "company_email": email})
    if errors:
        for msg in errors.values():
            st.error(msg)
        return
    with st.spinner("Running the agents: extraction → ML + company checks → fraud indicators → risk → decision..."):
        state = run_analysis(user["id"], cleaned)
    if state.get("fatal_error") or not state.get("report"):
        st.error(state.get("fatal_error") or "The analysis could not be completed.")
        return
    st.session_state["last_report"] = state["report"]
    go("results")
