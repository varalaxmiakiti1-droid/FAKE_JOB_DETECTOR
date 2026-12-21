
"""Authentication, registration and session management."""

import logging
import hmac
import hashlib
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
    """Securely hash a password using PBKDF2."""

    salt = secrets.token_hex(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        config.PBKDF2_ITERATIONS
    ).hex()

    return f"{salt}${hashed}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against its stored hash."""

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


def register_user(
    name: str,
    email: str,
    password: str,
    confirm: str
) -> tuple[bool, str]:

    name = (name or "").strip()
    email = (email or "").strip().lower()

    if not validate_name(name):
        return False, "Please enter your name (2-80 characters)."

    if len(name) > 80:
        return False, "Name must not exceed 80 characters."

    if not is_valid_email(email):
        return False, "Please enter a valid email address."

    if not validate_password(password):
        return False, "Password must contain at least 8 characters."

    if password != confirm:
        return False, "Passwords do not match."

    try:
        result = db.create_user(
            name,
            email,
            hash_password(password),
            "user"
        )

        if result is None or result is False:
            return False, "An account with this email already exists."

        logger.info("New user registered")
        return True, "Account created. You can now log in."

    except Exception:
        logger.exception("Registration failed")
        return False, "Registration failed. Please try again."


def login_user(email: str, password: str) -> tuple[bool, str]:

    email = (email or "").strip().lower()

    if not email or not password:
        return False, "Please enter email and password."

    try:
        user = db.get_user_by_email(email)

        if not user:
            return False, "Invalid email or password."

        stored_hash = user.get("password_hash", "")

        if not verify_password(password, stored_hash):
            return False, "Invalid email or password."

        st.session_state["user"] = {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"]
        }

        return True, "Login successful."

    except Exception:
        logger.exception("Login failed")
        return False, "Unable to log in. Please try again."


def current_user():

    return st.session_state.get("user")


def require_login():

    user = current_user()

    if not user:
        st.warning("Please log in to continue.")
        st.session_state["_goto"] = "login"
        st.stop()

    return user


def logout():

    st.session_state.pop("user", None)
    st.session_state.pop("last_report", None)
    st.session_state.pop("_goto", None)


def ensure_default_admin():

    email = config.ADMIN_EMAIL
    password = config.ADMIN_PASSWORD

    if not email or not password:
        return

    try:
        existing_user = db.get_user_by_email(email)

        if existing_user:
            return

        db.create_user(
            config.ADMIN_NAME,
            email,
            hash_password(password),
            "admin"
        )

        logger.info("Default admin account created.")

    except Exception:
        logger.exception("Could not create default admin account.")
