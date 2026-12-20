"""Detection history: a user's own past analyses."""
import pandas as pd
import streamlit as st

from auth.authentication import require_login
from database import db
from pages.results import render_report


def render() -> None:
    user = require_login()
    st.title("🕑 Detection History")
    rows = db.list_history(user["id"])
    if not rows:
        st.info("You haven't analysed any jobs yet.")
        return
    df = pd.DataFrame(rows)
    f = st.multiselect("Filter by result", ["Genuine", "Suspicious", "Fake"], default=["Genuine", "Suspicious", "Fake"])
    df = df[df["final_classification"].isin(f)]
    show = df[["result_id", "created_at", "company_name", "job_title", "ml_prediction", "risk_score",
               "final_classification", "company_status"]].rename(columns={
        "result_id": "ID", "created_at": "Date (UTC)", "company_name": "Company", "job_title": "Title",
        "ml_prediction": "ML", "risk_score": "Risk", "final_classification": "Result", "company_status": "Company check"})
    st.dataframe(show, hide_index=True)
    if df.empty:
        return
    st.divider()
    ids = df["result_id"].tolist()
    labels = {r.result_id: f"#{r.result_id} · {r.company_name} – {r.job_title} ({r.final_classification})"
              for r in df.itertuples()}
    chosen = st.selectbox("Inspect a past analysis", ids, format_func=lambda i: labels[i])
    report = db.get_detection(chosen, user_id=user["id"])   # ownership enforced in SQL
    if report:
        render_report(report)
    else:
        st.error("Record not found.")
