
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
    is_valid_email,
)

logger = logging.getLogger(__name__)


def hash_password(password: str) -> str:
    """Create a salted PBKDF2 password hash."""

    salt = secrets.token_hex(16)

    iterations = int(config.PBKDF2_ITERATIONS)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()

    return f"{salt}${hashed}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against its stored hash."""

    try:
        if not password or not stored_hash:
            return False

        salt, expected_hash = stored_hash.split("$", 1)

        if not salt or not expected_hash:
            return False

        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            int(config.PBKDF2_ITERATIONS),
        ).hex()

        return hmac.compare_digest(
            actual_hash,
            expected_hash,
        )

    except (ValueError, TypeError, AttributeError):
        logger.warning("Password verification failed.")
        return False


def register_user(name, email, password, confirm):
    """Register a new normal user."""

    name = (name or "").strip()
    email = (email or "").strip().lower()

    if not validate_name(name):
        return False, "Enter a valid name."

    if not is_valid_email(email):
        return False, "Enter a valid email address."

    if not validate_password(password):
        return False, "Password must contain at least 8 characters."

    if password != confirm:
        return False, "Passwords do not match."

    try:
        result = db.create_user(
            name,
            email,
            hash_password(password),
            "user",
        )

        if result is None:
            return False, "An account with this email already exists."

        return True, "Registration successful. Please log in."

    except Exception:
        logger.exception("User registration failed.")
        return False, "Registration failed. Please try again."


def login_user(email, password):
    """Authenticate a user and create a session."""

    email = (email or "").strip().lower()

    if not is_valid_email(email) or not password:
        return False, "Enter valid login details."

    try:
        user = db.get_user_by_email(email)

        if not user:
            return False, "Invalid email or password."

        # Support both sqlite3.Row and dictionary results.
        user = dict(user)

        stored_hash = user.get("password_hash", "")

        if not verify_password(password, stored_hash):
            return False, "Invalid email or password."

        st.session_state["user"] = {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
        }

        return True, "Login successful."

    except Exception:
        logger.exception("Login failed.")
        return False, "Unable to log in. Please try again."


def current_user():
    """Return the currently logged-in user."""

    return st.session_state.get("user")


def require_login():
    """Stop access when the user is not logged in."""

    user = current_user()

    if not user:
        st.warning("Please log in to continue.")
        st.session_state["_goto"] = "login"
        st.stop()

    return user


def require_admin():
    """Allow access only to authenticated administrators."""

    user = require_login()

    if user.get("role") != "admin":
        st.error("You do not have permission to access this page.")
        st.stop()

    return user


def logout():
    """Clear the current user's session."""

    st.session_state.pop("user", None)
    st.session_state.pop("last_report", None)
    st.session_state.pop("_goto", None)


def ensure_default_admin():
    """Create the configured admin account if it does not exist."""

    admin_email = (config.ADMIN_EMAIL or "").strip().lower()
    admin_password = config.ADMIN_PASSWORD
    admin_name = config.ADMIN_NAME

    if not admin_email or not admin_password:
        logger.warning("Default admin credentials are not configured.")
        return

    try:
        existing = db.get_user_by_email(admin_email)

        if existing:
            return

        result = db.create_user(
            admin_name,
            admin_email,
            hash_password(admin_password),
            "admin",
        )

        if result is None:
            logger.warning("Default admin account could not be created.")
        else:
            logger.info("Default admin account created.")

    except Exception:
        logger.exception("Default admin setup failed.")
