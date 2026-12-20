"""Report a suspicious job + view your own reports."""
import pandas as pd
import streamlit as st

from auth.authentication import require_login
from database import db
from utils.validators import clean_text, normalize_url, is_valid_email


def render() -> None:
    user = require_login()
    st.title("🚩 Report a Fake Job")
    tab1, tab2, tab3 = st.tabs(["Report an analysed job", "Report a job manually", "My reports"])

    with tab1:
        jobs = db.reportable_jobs(user["id"])
        if not jobs:
            st.info("No unreported analysed jobs. Analyse a job first, or use the manual tab.")
        else:
            ids = [j["job_id"] for j in jobs]
            pre = st.session_state.pop("report_job_id", None)
            labels = {j["job_id"]: f"{j['company_name']} – {j['job_title']} ({j['final_classification']}, risk {j['risk_score']:.0f})" for j in jobs}
            with st.form("report_existing"):
                job_id = st.selectbox("Job", ids, index=ids.index(pre) if pre in ids else 0, format_func=lambda i: labels[i])
                reason = st.text_area("Why do you think this job is fake or suspicious? *", max_chars=2000, height=140)
                ok = st.form_submit_button("Submit report", type="primary")
            if ok:
                reason = clean_text(reason, 2000)
                if len(reason) < 20:
                    st.error("Please describe the problem in at least 20 characters.")
                else:
                    done, msg = db.create_report(job_id, user["id"], reason)
                    (st.success if done else st.error)("✅ Thank you – your report was submitted for admin review." if done else msg)

    with tab2:
        with st.form("report_manual"):
            c1, c2 = st.columns(2)
            company = c1.text_input("Company name *", max_chars=120)
            title = c2.text_input("Job title *", max_chars=120)
            c3, c4 = st.columns(2)
            website = c3.text_input("Website (optional)", max_chars=300)
            email = c4.text_input("Contact email (optional)", max_chars=254)
            desc = st.text_area("Job details / message received (optional)", max_chars=5000, height=100)
            reason = st.text_area("What makes it fake or suspicious? *", max_chars=2000, height=120)
            ok = st.form_submit_button("Submit report", type="primary")
        if ok:
            company, title, reason = clean_text(company, 120), clean_text(title, 120), clean_text(reason, 2000)
            website, email = clean_text(website, 300), clean_text(email, 254).lower()
            if len(company) < 2 or len(title) < 3:
                st.error("Company name and job title are required.")
            elif len(reason) < 20:
                st.error("Please describe the problem in at least 20 characters.")
            elif website and not normalize_url(website):
                st.error("Website is not a valid URL.")
            elif email and not is_valid_email(email):
                st.error("Email is not valid.")
            else:
                job_id = db.find_user_job(user["id"], company, title, website) or db.create_job_stub(
                    user["id"], company, title, clean_text(desc, 5000), website, email)
                done, msg = db.create_report(job_id, user["id"], reason)
                (st.success if done else st.error)("✅ Thank you – your report was submitted for admin review." if done else msg)

    with tab3:
        rows = db.user_reports(user["id"])
        if rows:
            st.dataframe(pd.DataFrame(rows).rename(columns={
                "id": "ID", "company_name": "Company", "job_title": "Title", "report_reason": "Reason",
                "status": "Status", "created_at": "Submitted (UTC)"}), hide_index=True)
        else:
            st.info("You haven't submitted any reports.")
