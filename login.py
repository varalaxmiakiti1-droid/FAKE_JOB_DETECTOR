import streamlit as st

from auth.authentication import authenticate, login_user
from utils.helpers import go


def render() -> None:
    st.title("🔐 Login")
    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in", type="primary")
    if submitted:
        user, msg = authenticate(email, password)
        if user:
            login_user(user)
            go("analysis")
        else:
            st.error(msg)
    st.caption("No account yet? Use **Register** in the sidebar.")
