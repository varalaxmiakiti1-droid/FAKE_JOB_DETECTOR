import streamlit as st

from auth.authentication import register_user


def render() -> None:
    st.title("📝 Create an account")
    with st.form("register_form"):
        name = st.text_input("Full name", max_chars=80)
        email = st.text_input("Email", max_chars=254)
        password = st.text_input("Password", type="password", help="At least 8 characters, with a letter and a digit.")
        confirm = st.text_input("Confirm password", type="password")
        submitted = st.form_submit_button("Register", type="primary")
    if submitted:
        ok, msg = register_user(name, email, password, confirm)
        (st.success if ok else st.error)(msg)
        if ok:
            st.info("Go to **Login** in the sidebar to sign in.")
