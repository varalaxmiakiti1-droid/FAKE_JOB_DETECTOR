
"""Detection history: a user's own past analyses."""

import logging

import pandas as pd
import streamlit as st

from auth.authentication import require_login
from database import db
from pages.results import render_report

logger = logging.getLogger(__name__)


def render() -> None:
    """Display the logged-in user's analysis history."""

    user = require_login()

    st.title("🕑 Detection History")

    try:
        rows = db.list_history(user["id"])

        if not rows:
            st.info("You haven't analysed any jobs yet.")
            return

        df = pd.DataFrame(rows)

        if df.empty:
            st.info("No detection history available.")
            return

        required_columns = [
            "result_id",
            "created_at",
            "company_name",
            "job_title",
            "ml_prediction",
            "risk_score",
            "final_classification",
            "company_status",
        ]

        for column in required_columns:
            if column not in df.columns:
                df[column] = ""

        st.subheader("Your Previous Analyses")

        results = ["Genuine", "Suspicious", "Fake"]

        selected_results = st.multiselect(
            "Filter by result",
            results,
            default=results,
        )

        filtered_df = df[
            df["final_classification"].isin(selected_results)
        ].copy()

        if filtered_df.empty:
            st.info("No records found for the selected filters.")
            return

        show = filtered_df[
            required_columns
        ].rename(
            columns={
                "result_id": "ID",
                "created_at": "Date (UTC)",
                "company_name": "Company",
                "job_title": "Title",
                "ml_prediction": "ML",
                "risk_score": "Risk",
                "final_classification": "Result",
                "company_status": "Company check",
            }
        )

        st.dataframe(
            show,
            hide_index=True,
            use_container_width=True,
        )

        st.divider()

        st.subheader("Inspect Previous Analysis")

        ids = filtered_df["result_id"].tolist()

        labels = {
            row["result_id"]: (
                f"#{row['result_id']} · "
                f"{row['company_name']} – "
                f"{row['job_title']} "
                f"({row['final_classification']})"
            )
            for _, row in filtered_df.iterrows()
        }

        chosen = st.selectbox(
            "Select an analysis",
            ids,
            format_func=lambda item: labels.get(
                item,
                f"Analysis #{item}",
            ),
        )

        if st.button(
            "View Selected Report",
            type="primary",
            use_container_width=True,
        ):

            report = db.get_detection(
                chosen,
                user_id=user["id"],
            )

            if report:
                if not isinstance(report, dict):
                    report = dict(report)

                st.session_state["history_report"] = report

            else:
                st.error("Record not found.")
                st.session_state.pop("history_report", None)

        report = st.session_state.get("history_report")

        if report:
            st.divider()
            st.subheader("Previous Analysis Report")

            render_report(report)

    except Exception:
        logger.exception("Unable to load detection history.")

        st.error(
            "Unable to load your detection history. "
            "Please try again."
        )
