"""Registration, login, password hashing (PBKDF2-HMAC-SHA256) and role guards."""
import base64
import hashlib
import hmac
import logging
import secrets
import time
from typing import Any, Dict, Optional, Tuple

import streamlit as st

import config
from database import db
from utils.validators import is_valid_email, validate_name, validate_password

logger = logging.getLogger(__name__)
_ALGO = "pbkdf2_sha256"


# ---------------------------------------------------------------- hashing
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, config.PBKDF2_ITERATIONS)
    return f"{_ALGO}${config.PBKDF2_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters, salt_b64, hash_b64 = stored.split("$")
        if algo != _ALGO:
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.b64decode(salt_b64), int(iters))
        return hmac.compare_digest(dk, base64.b64decode(hash_b64))
    except (ValueError, TypeError):
        return False


_DUMMY_HASH = hash_password("dummy-password-for-timing")


# ---------------------------------------------------------------- operations
def register_user(name: str, email: str, password: str, confirm: str) -> Tuple[bool, str]:
    name, email = (name or "").strip(), (email or "").strip().lower()
    if not validate_name(name):
        return False, "Please enter your name (2-80 characters)."
    if not is_valid_email(email):
        return False, "Please enter a valid email address."
    errs = validate_password(password)
    if errs:
        return False, " ".join(errs)
    if password != confirm:
        return False, "Passwords do not match."
    # Public registration ALWAYS creates a normal user. Admins come from ADMIN_* env or an existing admin.
    if db.create_user(name, email, hash_password(password), "user") is None:
        return False, "An account with this email already exists."
    logger.info("New user registered (id lookup by email omitted from log)")
    return True, "Account created. You can now log in."


def authenticate(email: str, password: str) -> Tuple[Optional[Dict[str, Any]], str]:
    now = time.time()
    locked_until = st.session_state.get("_lock_until", 0)
    if now < locked_until:
        return None, f"Too many failed attempts. Try again in {int(locked_until - now) + 1}s."
    user = db.get_user_by_email((email or "").strip().lower())
    ok = verify_password(password or "", user["password_hash"] if user else _DUMMY_HASH)
    if user and ok:
        st.session_state["_failed"] = 0
        return {k: user[k] for k in ("id", "name", "email", "role")}, "ok"
    st.session_state["_failed"] = st.session_state.get("_failed", 0) + 1
    if st.session_state["_failed"] >= config.MAX_LOGIN_ATTEMPTS:
        st.session_state["_lock_until"] = now + config.LOGIN_LOCKOUT_SECONDS
        st.session_state["_failed"] = 0
    return None, "Invalid email or password."


def ensure_default_admin() -> None:
    """Create the bootstrap admin from ADMIN_EMAIL / ADMIN_PASSWORD if it does not exist."""
    if not (config.ADMIN_EMAIL and config.ADMIN_PASSWORD):
        return
    if db.get_user_by_email(config.ADMIN_EMAIL):
        return
    if validate_password(config.ADMIN_PASSWORD) or not is_valid_email(config.ADMIN_EMAIL):
        logger.warning("ADMIN_EMAIL/ADMIN_PASSWORD in .env are invalid; admin not created.")
        return
    db.create_user(config.ADMIN_NAME, config.ADMIN_EMAIL, hash_password(config.ADMIN_PASSWORD), "admin")
    logger.info("Bootstrap admin account created.")


# ---------------------------------------------------------------- session helpers
def login_user(user: Dict[str, Any]) -> None:
    st.session_state["user"] = user


def logout() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]


def current_user() -> Optional[Dict[str, Any]]:
    return st.session_state.get("user")


def require_login() -> Dict[str, Any]:
    user = current_user()
    if not user:
        st.warning("Please log in to use this page.")
        st.stop()
    return user


def require_admin() -> Dict[str, Any]:
    user = require_login()
    # Re-check the role in the database so a demoted admin loses access immediately.
    fresh = db.get_user(user["id"])
    if not fresh or fresh["role"] != "admin":
        st.error("⛔ Administrator access required.")
        st.stop()
    return user
