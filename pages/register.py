
import streamlit as st
import re
from validators import validate_password
from database import create_user


def register_page():

    st.title("Create Your Account")
    st.write("Register to use Fake Job Detector")

    with st.form("register_form"):

        username = st.text_input(
            "Username",
            placeholder="Enter your username"
        )

        email = st.text_input(
            "Email",
            placeholder="Enter your email address"
        )

        password = st.text_input(
            "Password",
            type="password",
            help="At least 8 characters."
        )

        confirm_password = st.text_input(
            "Confirm Password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Register",
            use_container_width=True
        )

        if submitted:

            if not username or not email or not password or not confirm_password:
                st.error("Please fill in all fields.")

            elif not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                st.error("Please enter a valid email address.")

            elif password != confirm_password:
                st.error("Passwords do not match.")

            elif not validate_password(password):
                st.error("Password must contain at least 8 characters.")

            else:
                try:
                    result = create_user(username, email, password)

                    if result:
                        st.success("Registration successful! Please login.")
                    else:
                        st.error("Username or email already exists.")

                except Exception as e:
                    st.error(f"Registration failed: {e}")
