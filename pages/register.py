
"""User registration page."""

import streamlit as st

from auth.authentication import register_user
from utils.helpers import go


def render() -> None:
    st.title("📝 Create Your Account")
    st.write("Register to use Fake Job Detector.")

    with st.form("register_form"):
        name = st.text_input("Full Name")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input(
            "Confirm Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Register",
            type="primary",
            use_container_width=True
        )

    if submitted:
        success, message = register_user(
            name, email, password, confirm_password
        )

        if success:
            st.success(message)
            st.info("Please login with your new account.")
            if st.button("Go to Login"):
                go("login")
        else:
            st.error(message)

    st.caption("Already have an account? Go to Login.")
