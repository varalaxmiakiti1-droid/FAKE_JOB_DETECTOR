
"""Report a suspicious job + view your own reports."""

import pandas as pd
import streamlit as st

from auth.authentication import require_login
from database import db
from utils.validators import clean_text, normalize_url, is_valid_email


def safe_score(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def render() -> None:
    user = require_login()

    st.title("🚩 Report a Fake Job")

    tab1, tab2, tab3 = st.tabs([
        "Report an analysed job",
        "Report a job manually",
        "My reports"
    ])

    # Report an already analysed job
    with tab1:
        jobs = db.reportable_jobs(user["id"])

        if not jobs:
            st.info(
                "No unreported analysed jobs. Analyse a job first, "
                "or use the manual tab."
            )
        else:
            ids = [j["job_id"] for j in jobs]

            pre = st.session_state.pop("report_job_id", None)

            labels = {
                j["job_id"]: (
                    f"{j['company_name']} – {j['job_title']} "
                    f"({j['final_classification']}, "
                    f"risk {safe_score(j.get('risk_score')):.0f})"
                )
                for j in jobs
            }

            with st.form("report_existing"):
                job_id = st.selectbox(
                    "Job",
                    ids,
                    index=ids.index(pre) if pre in ids else 0,
                    format_func=lambda i: labels[i]
                )

                reason = st.text_area(
                    "Why do you think this job is fake or suspicious? *",
                    max_chars=2000,
                    height=140
                )

                submitted = st.form_submit_button(
                    "Submit report",
                    type="primary"
                )

            if submitted:
                reason = clean_text(reason, 2000)

                if len(reason) < 20:
                    st.error(
                        "Please describe the problem in at least 20 characters."
                    )
                else:
                    done, msg = db.create_report(
                        job_id,
                        user["id"],
                        reason
                    )

                    if done:
                        st.success(
                            "✅ Thank you – your report was submitted for admin review."
                        )
                    else:
                        st.error(msg)

    # Manually report a job
    with tab2:
        with st.form("report_manual"):
            c1, c2 = st.columns(2)

            company = c1.text_input(
                "Company name *",
                max_chars=120
            )

            title = c2.text_input(
                "Job title *",
                max_chars=120
            )

            c3, c4 = st.columns(2)

            website = c3.text_input(
                "Website (optional)",
                max_chars=300
            )

            email = c4.text_input(
                "Contact email (optional)",
                max_chars=254
            )

            desc = st.text_area(
                "Job details / message received (optional)",
                max_chars=5000,
                height=100
            )

            reason = st.text_area(
                "What makes it fake or suspicious? *",
                max_chars=2000,
                height=120
            )

            submitted = st.form_submit_button(
                "Submit report",
                type="primary"
            )

        if submitted:
            company = clean_text(company, 120)
            title = clean_text(title, 120)
            reason = clean_text(reason, 2000)
            website = clean_text(website, 300)
            email = clean_text(email, 254).lower()
            desc = clean_text(desc, 5000)

            if len(company) < 2 or len(title) < 3:
                st.error("Company name and job title are required.")

            elif len(reason) < 20:
                st.error(
                    "Please describe the problem in at least 20 characters."
                )

            elif website and not normalize_url(website):
                st.error("Website is not a valid URL.")

            elif email and not is_valid_email(email):
                st.error("Email is not valid.")

            else:
                job_id = db.find_user_job(
                    user["id"],
                    company,
                    title,
                    website
                )

                if not job_id:
                    job_id = db.create_job_stub(
                        user["id"],
                        company,
                        title,
                        desc,
                        website,
                        email
                    )

                if not job_id:
                    st.error("Unable to create the job report. Please try again.")
                else:
                    done, msg = db.create_report(
                        job_id,
                        user["id"],
                        reason
                    )

                    if done:
                        st.success(
                            "✅ Thank you – your report was submitted for admin review."
                        )
                    else:
                        st.error(msg)

    # View user's submitted reports
    with tab3:
        rows = db.user_reports(user["id"])

        if rows:
            df = pd.DataFrame(rows)

            df = df.rename(columns={
                "id": "ID",
                "company_name": "Company",
                "job_title": "Title",
                "report_reason": "Reason",
                "status": "Status",
                "created_at": "Submitted (UTC)"
            })

            st.dataframe(
                df,
                hide_index=True,
                use_container_width=True
            )
        else:
            st.info("You haven't submitted any reports.")
