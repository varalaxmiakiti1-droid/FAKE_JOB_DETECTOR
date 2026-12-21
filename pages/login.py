
"""User login page."""

import streamlit as st

from auth.authentication import login_user
from utils.helpers import go


def render() -> None:
    st.title("🔐 Login")

    st.write("Welcome back! Log in to check job authenticity.")

    with st.form("login_form"):
        email = st.text_input(
            "Email",
            placeholder="Enter your email address",
        )

        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password",
        )

        submitted = st.form_submit_button(
            "Log in",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        if not email.strip() or not password:
            st.error("Please enter both email and password.")
            return

        success, message = login_user(email, password)

        if success:
            st.success(message)
            go("analysis")
        else:
            st.error(message)

    st.divider()

    st.caption(
        "No account yet? Use Register in the sidebar."
    )
