"""Fake Job Offer Detector - Streamlit entry point.   Run:  streamlit run app.py"""
import streamlit as st

import config
from auth.authentication import current_user, ensure_default_admin, logout
from database.db import init_db
from pages import admin_dashboard, history, home, job_analysis, login, register, reports, results
from utils.helpers import setup_logging

st.set_page_config(page_title=config.APP_NAME, page_icon="🛡️", layout="wide")
setup_logging()

CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1200px;}
[data-testid="stMetric"] {background: rgba(75,107,251,0.07); border-radius: 12px; padding: 12px 16px;}
[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,0.2);}
</style>
"""


def main() -> None:
    init_db()
    ensure_default_admin()
    st.markdown(CSS, unsafe_allow_html=True)   # static CSS only; no user content is ever injected as HTML
    user = current_user()

    # st.navigation replaces automatic discovery of the pages/ folder, so each module is just a render() function.
    P = {
        "home": st.Page(home.render, title="Home", icon="🏠", url_path="home", default=True),
        "login": st.Page(login.render, title="Login", icon="🔐", url_path="login"),
        "register": st.Page(register.render, title="Register", icon="📝", url_path="register"),
        "analysis": st.Page(job_analysis.render, title="Analyze Job", icon="🔍", url_path="analyze"),
        "results": st.Page(results.render, title="Results", icon="📋", url_path="results"),
        "history": st.Page(history.render, title="History", icon="🕑", url_path="history"),
        "reports": st.Page(reports.render, title="Report a Job", icon="🚩", url_path="report"),
        "admin": st.Page(admin_dashboard.render, title="Admin Dashboard", icon="🛠️", url_path="admin"),
    }
    if not user:
        nav = {"Welcome": [P["home"], P["login"], P["register"]]}
        available = {k: P[k] for k in ("home", "login", "register")}
    else:
        nav = {"Main": [P["home"], P["analysis"], P["results"], P["history"], P["reports"]]}
        available = {k: P[k] for k in ("home", "analysis", "results", "history", "reports")}
        if user["role"] == "admin":
            nav["Admin"] = [P["admin"]]
            available["admin"] = P["admin"]

    with st.sidebar:
        st.markdown(f"### 🛡️ {config.APP_NAME}")
        if user:
            st.caption(f"Signed in as **{user['name']}** ({user['role']})")
            if st.button("Log out"):
                logout()
                st.rerun()

    page = st.navigation(nav)
    target = st.session_state.pop("_goto", None)
    if target in available:
        st.switch_page(available[target])
    page.run()


main()
