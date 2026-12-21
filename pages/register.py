
"""User registration page."""

import streamlit as st

from auth.authentication import register_user
from utils.helpers import go


def render() -> None:
    st.title("📝 Create Your Account")

    st.write("Register to use Fake Job Detector.")

    with st.form("register_form"):
        name = st.text_input(
            "Full Name",
            placeholder="Enter your full name",
            max_chars=80,
        )

        email = st.text_input(
            "Email",
            placeholder="Enter your email address",
            max_chars=254,
        )

        password = st.text_input(
            "Password",
            type="password",
            help="Password must contain at least 8 characters.",
        )

        confirm_password = st.text_input(
            "Confirm Password",
            type="password",
        )

        submitted = st.form_submit_button(
            "Register",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        if not all([
            name.strip(),
            email.strip(),
            password,
            confirm_password,
        ]):
            st.error("Please fill in all fields.")
            return

        success, message = register_user(
            name,
            email,
            password,
            confirm_password,
        )

        if success:
            st.success(message)
            st.info("Your account has been created. Please log in.")

            if st.button("Go to Login", type="primary"):
                go("login")

        else:
            st.error(message)

    st.divider()

    st.caption("Already have an account? Go to Login.")
