
"""User login page."""

import streamlit as st

from auth.authentication import login_user
from utils.helpers import go


def render() -> None:
    st.title("🔐 Login")

    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")

        submitted = st.form_submit_button(
            "Log in",
            type="primary"
        )

    if submitted:
        success, message = login_user(email, password)

        if success:
            st.success(message)
            go("analysis")
        else:
            st.error(message)

    st.caption("No account yet? Use Register in the sidebar.")
