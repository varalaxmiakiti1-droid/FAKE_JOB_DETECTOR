
"""Authentication, registration and session management."""

import hashlib
import hmac
import logging
import secrets

import streamlit as st
import config

from database import db
from utils.validators import (
    validate_name,
    validate_password,
    is_valid_email
)

logger = logging.getLogger(__name__)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        config.PBKDF2_ITERATIONS
    ).hex()

    return f"{salt}${hashed}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hash = stored_hash.split("$", 1)

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            config.PBKDF2_ITERATIONS
        ).hex()

        return hmac.compare_digest(actual_hash, expected_hash)

    except (ValueError, AttributeError):
        return False


def register_user(name, email, password, confirm):
    if not validate_name(name):
        return False, "Enter a valid name."

    if not is_valid_email(email):
        return False, "Enter a valid email address."

    if not validate_password(password):
        return False, "Password must contain at least 8 characters."

    if password != confirm:
        return False, "Passwords do not match."

    result = db.create_user(
        name,
        email,
        hash_password(password),
        "user"
    )

    if result is None:
        return False, "An account with this email already exists."

    return True, "Registration successful. Please log in."


def login_user(email, password):
    if not is_valid_email(email) or not password:
        return False, "Enter valid login details."

    user = db.get_user_by_email(email)

    if not user or not verify_password(
        password,
        user.get("password_hash", "")
    ):
        return False, "Invalid email or password."

    st.session_state["user"] = {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"]
    }

    return True, "Login successful."


def current_user():
    return st.session_state.get("user")


def require_login():
    user = current_user()

    if not user:
        st.warning("Please log in to continue.")
        st.session_state["_goto"] = "login"
        st.stop()

    return user


def require_admin():
    user = require_login()

    if user.get("role") != "admin":
        st.error("You do not have permission to access this page.")
        st.stop()

    return user


def logout():
    st.session_state.pop("user", None)
    st.session_state.pop("last_report", None)
    st.session_state.pop("_goto", None)


def ensure_default_admin():
    if not config.ADMIN_EMAIL or not config.ADMIN_PASSWORD:
        return

    existing = db.get_user_by_email(config.ADMIN_EMAIL)

    if not existing:
        db.create_user(
            config.ADMIN_NAME,
            config.ADMIN_EMAIL,
            hash_password(config.ADMIN_PASSWORD),
            "admin"
        )
