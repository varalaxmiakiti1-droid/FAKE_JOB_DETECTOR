
"""Admin-only dashboard for Fake Job Detector."""

import json
import logging

import pandas as pd
import plotly.express as px
import streamlit as st

import config
from auth.authentication import require_admin
from database import db
from ml.predict import is_model_available
from pages.results import render_report

logger = logging.getLogger(__name__)

COLORS = {
    "Genuine": "#2e9e5b",
    "Suspicious": "#e0a100",
    "Fake": "#d63b3b"
}


def overview():

    st.header("Dashboard Overview")

    try:
        stats = db.get_stats()

        columns = st.columns(4)

        columns[0].metric(
            "Registered Users",
            stats.get("users", 0)
        )

        columns[1].metric(
            "Jobs Analysed",
            stats.get("analyzed", 0)
        )

        columns[2].metric(
            "User Reports",
            stats.get("reports", 0)
        )

        columns[3].metric(
            "ML Model",
            "Loaded" if is_model_available() else "Not trained"
        )

        st.divider()

        c1, c2, c3 = st.columns(3)

        c1.metric("Fake Jobs", stats.get("fake", 0))
        c2.metric("Suspicious Jobs", stats.get("suspicious", 0))
        c3.metric("Genuine Jobs", stats.get("genuine", 0))

        if not stats.get("analyzed", 0):
            st.info("No job analysis available yet.")
            return

        left, right = st.columns(2)

        distribution = pd.DataFrame({
            "Result": ["Fake", "Suspicious", "Genuine"],
            "Count": [
                stats.get("fake", 0),
                stats.get("suspicious", 0),
                stats.get("genuine", 0)
            ]
        })

        left.plotly_chart(
            px.pie(
                distribution,
                names="Result",
                values="Count",
                hole=0.4,
                color="Result",
                color_discrete_map=COLORS,
                title="Job Classification"
            ),
            use_container_width=True
        )

        scores = pd.DataFrame({
            "Risk Score": db.risk_scores()
        })

        right.plotly_chart(
            px.histogram(
                scores,
                x="Risk Score",
                nbins=20,
                title="Risk Score Distribution"
            ),
            use_container_width=True
        )

        st.subheader("Recent Activity")

        recent = pd.DataFrame(db.recent_detections(15))

        if not recent.empty:
            st.dataframe(
                recent,
                use_container_width=True,
                hide_index=True
            )

    except Exception:
        logger.exception("Dashboard overview failed")
        st.error("Unable to load dashboard statistics.")


def reports():

    st.header("User Reports")

    try:
        status = st.selectbox(
            "Filter Reports",
            ["All"] + config.REPORT_STATUSES
        )

        rows = db.list_reports(status)

        if not rows:
            st.info("No reports available.")
            return

        df = pd.DataFrame(rows)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        report_id = st.selectbox(
            "Select Report",
            df["id"].tolist()
        )

        report = next(
            item for item in rows
            if item["id"] == report_id
        )

        st.write("Reporter:", report.get("reporter", "Unknown"))
        st.write("Reason:", report.get("report_reason", ""))

        with st.form("review_report_form"):

            new_status = st.selectbox(
                "New Status",
                config.REPORT_STATUSES
            )

            note = st.text_area("Admin Note")

            submitted = st.form_submit_button(
                "Update Report"
            )

            if submitted:

                if db.update_report(
                    report_id,
                    new_status,
                    note.strip()
                ):
                    st.success("Report updated successfully.")
                    st.rerun()
                else:
                    st.error("Could not update report.")

        if report.get("result_id"):

            with st.expander("View Job Analysis"):

                result = db.get_detection(
                    report["result_id"]
                )

                if result:
                    render_report(result)

    except Exception:
        logger.exception("Report section failed")
        st.error("Unable to load reports.")


def users():

    st.header("User Management")

    try:
        user_data = db.list_users()

        if not user_data:
            st.info("No users registered.")
            return

        df = pd.DataFrame(user_data)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        admin = st.session_state.get("user", {})

        if "id" not in admin:
            st.warning("Admin session not found.")
            return

        other_users = df[
            df["id"] != admin["id"]
        ]

        if other_users.empty:
            st.info("No other users available.")
            return

        st.subheader("Change User Role")

        with st.form("change_role_form"):

            selected_id = st.selectbox(
                "Select User",
                other_users["id"].tolist()
            )

            selected_role = st.selectbox(
                "Select Role",
                ["user", "admin"]
            )

            submitted = st.form_submit_button(
                "Update Role"
            )

            if submitted:

                if (
                    selected_role == "user"
                    and db.count_admins() <= 1
                    and other_users.loc[
                        other_users["id"] == selected_id,
                        "role"
                    ].iloc[0] == "admin"
                ):
                    st.error("Cannot remove the last admin.")

                elif db.set_user_role(
                    selected_id,
                    selected_role
                ):
                    st.success("Role updated.")
                    st.rerun()

                else:
                    st.error("Role update failed.")

    except Exception:
        logger.exception("User management failed")
        st.error("Unable to load users.")


def model_info():

    st.header("ML Model Information")

    try:
        if config.METRICS_PATH.exists():

            metadata = json.loads(
                config.METRICS_PATH.read_text(
                    encoding="utf-8"
                )
            )

            st.write(
                "Selected Model:",
                metadata.get("selected_model", "Unknown")
            )

            st.write(
                "Training Date:",
                metadata.get("trained_at", "Unknown")
            )

            if metadata.get("results"):

                model_results = []

                for name, values in metadata["results"].items():

                    model_results.append({
                        "Model": name,
                        **{
                            key: value
                            for key, value in values.items()
                            if key != "confusion_matrix"
                        }
                    })

                st.dataframe(
                    pd.DataFrame(model_results),
                    use_container_width=True,
                    hide_index=True
                )

            st.success("Model information loaded.")

        else:
            st.warning(
                "No trained model information found."
            )

    except Exception:
        logger.exception("Model information failed")
        st.error("Unable to load model information.")


def render():

    admin = require_admin()

    if not admin:
        st.error("Admin access required.")
        return

    st.title("🛠️ Admin Dashboard")

    st.caption(
        "Manage users, review reports and monitor AI job detection."
    )

    tab1, tab2, tab3, tab4 = st.tabs([
        "Overview",
        "Reports",
        "Users",
        "Model"
    ])

    with tab1:
        overview()

    with tab2:
        reports()

    with tab3:
        users()

    with tab4:
        model_info()


def admin_dashboard():
    """Compatibility function for app.py."""
    render()
