
"""Fake Job Offer Detector - Streamlit entry point."""

import logging

import streamlit as st
import config

from auth.authentication import (
    current_user,
    ensure_default_admin,
    logout
)

from database.db import init_db

# Page imports
from pages.home import render as home_render
from pages.login import render as login_render
from pages.register import render as register_render
from pages.job_analysis import render as analysis_render
from pages.results import render as results_render
from pages.history import render as history_render
from pages.reports import render as reports_render
from pages.admin_dashboard import render as admin_render

from utils.helpers import setup_logging


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title=config.APP_NAME,
    page_icon="🛡️",
    layout="wide"
)

setup_logging()

logger = logging.getLogger(__name__)

CSS = """
<style>
.block-container {
    padding-top: 2rem;
    max-width: 1200px;
}

[data-testid="stMetric"] {
    background: rgba(75,107,251,0.07);
    border-radius: 12px;
    padding: 12px 16px;
}

[data-testid="stSidebar"] {
    border-right: 1px solid rgba(128,128,128,0.2);
}
</style>
"""


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():

    try:
        # Initialize database
        init_db()
        ensure_default_admin()

        st.markdown(CSS, unsafe_allow_html=True)

        user = current_user()

        # ------------------------------------------
        # PAGE DEFINITIONS
        # ------------------------------------------

        pages = {
            "home": st.Page(
                home_render,
                title="Home",
                icon="🏠",
                url_path="home",
                default=True
            ),

            "login": st.Page(
                login_render,
                title="Login",
                icon="🔐",
                url_path="login"
            ),

            "register": st.Page(
                register_render,
                title="Register",
                icon="📝",
                url_path="register"
            ),

            "analysis": st.Page(
                analysis_render,
                title="Analyze Job",
                icon="🔍",
                url_path="analyze"
            ),

            "results": st.Page(
                results_render,
                title="Results",
                icon="📋",
                url_path="results"
            ),

            "history": st.Page(
                history_render,
                title="History",
                icon="🕑",
                url_path="history"
            ),

            "reports": st.Page(
                reports_render,
                title="Report a Job",
                icon="🚩",
                url_path="report"
            ),

            "admin": st.Page(
                admin_render,
                title="Admin Dashboard",
                icon="🛠️",
                url_path="admin"
            )
        }

        # ------------------------------------------
        # NAVIGATION
        # ------------------------------------------

        if not user:

            navigation = {
                "Welcome": [
                    pages["home"],
                    pages["login"],
                    pages["register"]
                ]
            }

            available = {
                key: pages[key]
                for key in ("home", "login", "register")
            }

        else:

            navigation = {
                "Main": [
                    pages["home"],
                    pages["analysis"],
                    pages["results"],
                    pages["history"],
                    pages["reports"]
                ]
            }

            available = {
                key: pages[key]
                for key in (
                    "home",
                    "analysis",
                    "results",
                    "history",
                    "reports"
                )
            }

            if user.get("role") == "admin":

                navigation["Admin"] = [
                    pages["admin"]
                ]

                available["admin"] = pages["admin"]

        # ------------------------------------------
        # SIDEBAR
        # ------------------------------------------

        with st.sidebar:

            st.markdown(
                f"### 🛡️ {config.APP_NAME}"
            )

            if user:

                st.caption(
                    f"Signed in as {user['name']} "
                    f"({user['role']})"
                )

                if st.button("Log out"):
                    logout()
                    st.rerun()

        # ------------------------------------------
        # RUN NAVIGATION
        # ------------------------------------------

        page = st.navigation(navigation)

        target = st.session_state.pop(
            "_goto",
            None
        )

        if target in available:
            st.switch_page(available[target])

        page.run()

    except Exception:
        logger.exception("Application startup failed")
        st.error(
            "Application encountered an error. "
            "Please check the application logs."
        )


# --------------------------------------------------
# APPLICATION START
# --------------------------------------------------

if __name__ == "__main__":
    main()
