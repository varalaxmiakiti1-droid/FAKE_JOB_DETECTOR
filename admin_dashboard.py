"""Admin-only dashboard: analytics, recent activity, report review, user management, model info."""
import json

import pandas as pd
import plotly.express as px
import streamlit as st

import config
from auth.authentication import require_admin
from database import db
from ml.predict import is_model_available
from pages.results import render_report

_COLORS = {"Genuine": "#2e9e5b", "Suspicious": "#e0a100", "Fake": "#d63b3b"}


def _overview() -> None:
    s = db.get_stats()
    c = st.columns(4)
    c[0].metric("Registered users", s["users"])
    c[1].metric("Jobs analysed", s["analyzed"])
    c[2].metric("User reports", s["reports"], f"{s['pending_reports']} pending", delta_color="off")
    c[3].metric("ML model", "Loaded" if is_model_available() else "Not trained")
    c = st.columns(3)
    c[0].metric("🔴 Fake detected", s["fake"])
    c[1].metric("🟡 Suspicious detected", s["suspicious"])
    c[2].metric("🟢 Genuine detected", s["genuine"])

    if not s["analyzed"]:
        st.info("No analyses yet – charts will appear once users analyse jobs.")
        return
    a, b = st.columns(2)
    dist = pd.DataFrame({"Result": ["Fake", "Suspicious", "Genuine"], "Count": [s["fake"], s["suspicious"], s["genuine"]]})
    a.plotly_chart(px.pie(dist, names="Result", values="Count", hole=0.45, color="Result", color_discrete_map=_COLORS,
                          title="Classification split"))
    scores = pd.DataFrame({"Risk score": db.risk_scores()})
    b.plotly_chart(px.histogram(scores, x="Risk score", nbins=20, range_x=[0, 100], title="Risk score distribution"))
    daily = pd.DataFrame(db.daily_counts())
    if not daily.empty:
        st.plotly_chart(px.bar(daily, x="day", y="n", color="classification", color_discrete_map=_COLORS,
                               labels={"day": "Date", "n": "Analyses", "classification": "Result"},
                               title="Detections per day"))
    st.subheader("Recent detection activity")
    recent = pd.DataFrame(db.recent_detections(15))
    st.dataframe(recent.rename(columns={"result_id": "ID", "created_at": "Time (UTC)", "user_name": "User",
                                        "company_name": "Company", "job_title": "Title",
                                        "final_classification": "Result", "risk_score": "Risk"}), hide_index=True)


def _reports(admin) -> None:
    status = st.selectbox("Filter by status", ["All"] + config.REPORT_STATUSES)
    rows = db.list_reports(status)
    if not rows:
        st.info("No reports match.")
        return
    df = pd.DataFrame(rows)
    st.dataframe(df[["id", "created_at", "status", "company_name", "job_title", "reporter",
                     "final_classification", "risk_score"]].rename(columns={
        "id": "Report", "created_at": "Submitted", "status": "Status", "company_name": "Company",
        "job_title": "Title", "reporter": "Reporter", "final_classification": "System result", "risk_score": "Risk"}),
        hide_index=True)
    st.divider()
    rid = st.selectbox("Review report", df["id"].tolist(),
                       format_func=lambda i: f"#{i} · {df.loc[df.id == i, 'company_name'].iloc[0]} – {df.loc[df.id == i, 'job_title'].iloc[0]}")
    r = next(x for x in rows if x["id"] == rid)
    st.markdown(f"**Reporter:** {r['reporter']} ({r['reporter_email']})  \n**Reason given:**")
    st.text(r["report_reason"])
    st.caption(f"Website: {r['website'] or '—'} · Email: {r['company_email'] or '—'}")
    with st.form(f"review_{rid}"):
        new_status = st.selectbox("Status", config.REPORT_STATUSES, index=config.REPORT_STATUSES.index(r["status"]))
        note = st.text_area("Admin note", value=r["admin_note"] or "", max_chars=1000)
        if st.form_submit_button("Update report", type="primary"):
            if db.update_report(rid, new_status, note.strip()):
                st.success("Report updated.")
                st.rerun()
            else:
                st.error("Update failed.")
    if r["result_id"]:
        with st.expander("Show the system's analysis of this job"):
            rep = db.get_detection(r["result_id"])
            if rep:
                render_report(rep)


def _users(admin) -> None:
    users = pd.DataFrame(db.list_users())
    st.dataframe(users.rename(columns={"id": "ID", "name": "Name", "email": "Email", "role": "Role",
                                       "created_at": "Joined (UTC)", "analyses": "Analyses"}), hide_index=True)
    st.subheader("Change a role")
    others = users[users["id"] != admin["id"]]
    if others.empty:
        st.caption("No other users yet.")
        return
    with st.form("role_form"):
        uid = st.selectbox("User", others["id"].tolist(),
                           format_func=lambda i: f"{others.loc[others.id == i, 'name'].iloc[0]} ({others.loc[others.id == i, 'email'].iloc[0]})")
        role = st.selectbox("New role", ["user", "admin"])
        if st.form_submit_button("Update role"):
            if role == "user" and db.count_admins() <= 1:
                st.error("Cannot remove the last admin.")
            elif db.set_user_role(uid, role):
                st.success("Role updated.")
                st.rerun()


def _model() -> None:
    if config.METRICS_PATH.exists():
        meta = json.loads(config.METRICS_PATH.read_text(encoding="utf-8"))
        st.markdown(f"**Selected model:** {meta['selected_model']} · trained {meta['trained_at']} · dataset `{meta['dataset_file']}` "
                    f"· train {meta['n_train']} / test {meta['n_test']}")
        rows = [{"Model": k, **{m: v for m, v in d.items() if m != "confusion_matrix"}} for k, d in meta["results"].items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.caption(meta["note"])
    else:
        st.warning("No trained model. Run `python -m ml.train_model` (see README).")


def render() -> None:
    admin = require_admin()
    st.title("🛠️ Admin Dashboard")
    t = st.tabs(["Overview", "Reports", "Users", "Model"])
    with t[0]:
        _overview()
    with t[1]:
        _reports(admin)
    with t[2]:
        _users(admin)
    with t[3]:
        _model()
