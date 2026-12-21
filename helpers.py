
"""Shared helpers: logging, PII redaction, salary parsing, node-safety wrapper, navigation."""

import functools
import logging
import re
from logging.handlers import RotatingFileHandler
from typing import Any, Callable, Dict, Optional

import config

logger = logging.getLogger(__name__)

SEVERITY_ORDER = {
    "Critical": 0,
    "High": 1,
    "Medium": 2,
    "Low": 3,
}

SEVERITY_ICON = {
    "Critical": "🔴",
    "High": "🟠",
    "Medium": "🟡",
    "Low": "🔵",
}

FREE_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.in",
    "yahoo.co.in", "ymail.com", "hotmail.com", "outlook.com",
    "live.com", "msn.com", "aol.com", "icloud.com", "me.com",
    "protonmail.com", "proton.me", "mail.com", "gmx.com",
    "zoho.com", "rediffmail.com", "yandex.com", "mail.ru",
    "inbox.com", "tutanota.com", "fastmail.com",
}

DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com",
    "tempmail.com", "temp-mail.org", "throwawaymail.com",
    "yopmail.com", "sharklasers.com", "trashmail.com",
    "getnada.com",
}

_setup_done = False


# ----------------------------------------------------------------
# LOGGING
# ----------------------------------------------------------------

def setup_logging() -> None:
    """Configure console and rotating file logging once per process."""

    global _setup_done

    if _setup_done:
        return

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if not root.handlers:
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        root.addHandler(console)

    try:
        config.LOG_DIR.mkdir(parents=True, exist_ok=True)

        file_handler = RotatingFileHandler(
            config.LOG_DIR / "app.log",
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)

    except OSError:
        logger.warning("File logging is unavailable. Using console logging.")

    _setup_done = True


# ----------------------------------------------------------------
# PII REDACTION
# ----------------------------------------------------------------

_EMAIL = re.compile(
    r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"
)

_PHONE = re.compile(
    r"(?<!\d)(?:\+?\d[\d\s().\-]{8,}\d)(?!\d)"
)

_LONG_ID = re.compile(r"\b\d{9,19}\b")


def redact_pii(text: str) -> str:
    """Mask emails, phone numbers and long digit strings."""

    if not text:
        return ""

    text = _EMAIL.sub("[email]", str(text))
    text = _PHONE.sub("[phone]", text)
    text = _LONG_ID.sub("[number]", text)

    return text


# ----------------------------------------------------------------
# SALARY PARSING
# ----------------------------------------------------------------

_MULT = {
    "k": 1_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "lac": 100_000,
    "lacs": 100_000,
    "lpa": 100_000,
    "m": 1_000_000,
    "million": 1_000_000,
    "crore": 10_000_000,
    "cr": 10_000_000,
}

_PERIOD_TO_ANNUAL = {
    "hour": 2080,
    "day": 260,
    "week": 52,
    "month": 12,
    "year": 1,
}

_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_UNIT = r"(?:k|lakhs?|lacs?|lpa|million|crore|cr|m)"

_RANGE_RE = re.compile(
    rf"(?P<first>{_NUMBER})\s*(?:-|–|—|\bto\b)\s*"
    rf"(?P<second>{_NUMBER})\s*(?P<unit>{_UNIT})?",
    re.IGNORECASE,
)

_VALUE_RE = re.compile(
    rf"(?P<number>{_NUMBER})\s*(?P<unit>{_UNIT})?",
    re.IGNORECASE,
)


def _to_number(value: str) -> Optional[float]:
    """Convert formatted salary number into float."""

    try:
        return float(value.replace(",", ""))
    except (ValueError, AttributeError):
        return None


def _multiplier(unit: Optional[str]) -> float:
    """Return the multiplier for a salary unit."""

    if not unit:
        return 1.0

    return _MULT.get(unit.lower(), 1.0)


def parse_salary(text: Optional[str]) -> Dict[str, Any]:
    """
    Best-effort salary parser.

    Supports examples:
    - ₹5,00,000 per year
    - 5-8 LPA
    - 50k-70k per month
    - $50k annually

    Returns None when a value cannot be determined.
    """

    info: Dict[str, Any] = {
        "raw": text or "",
        "currency": None,
        "min": None,
        "max": None,
        "period": None,
        "annual_max": None,
    }

    if not text:
        return info

    t = str(text).lower()

    # Currency detection
    if re.search(r"₹|\brs\.?\b|\binr\b|\blpa\b|\blakh|\blac", t):
        info["currency"] = "INR"
    elif "$" in t or "usd" in t:
        info["currency"] = "USD"
    elif "€" in t or re.search(r"\beur\b", t):
        info["currency"] = "EUR"
    elif "£" in t or re.search(r"\bgbp\b", t):
        info["currency"] = "GBP"

    values = []

    # Detect salary ranges first so shared units apply to both values.
    range_match = _RANGE_RE.search(t)

    if range_match:
        unit = range_match.group("unit")
        multiplier = _multiplier(unit)

        first = _to_number(range_match.group("first"))
        second = _to_number(range_match.group("second"))

        if first is not None and second is not None:
            values.extend([
                first * multiplier,
                second * multiplier,
            ])

        remaining = (
            t[:range_match.start()] + " " + t[range_match.end():]
        )

    else:
        remaining = t

    # Parse any additional salary values outside the detected range.
    for match in _VALUE_RE.finditer(remaining):
        number = _to_number(match.group("number"))

        if number is None:
            continue

        value = number * _multiplier(match.group("unit"))

        if value > 0:
            values.append(value)

    values = [value for value in values if value > 0]

    if values:
        info["min"] = min(values)
        info["max"] = max(values)

    # Detect salary period.
    if re.search(r"\bhourly\b|\bhour\b|/\s*hr\b|\bper hr\b", t):
        info["period"] = "hour"

    elif re.search(r"\bdaily\b|\bday\b|/\s*day\b", t):
        info["period"] = "day"

    elif re.search(r"\bweekly\b|\bweek\b", t):
        info["period"] = "week"

    elif re.search(r"\bmonthly\b|\bmonth\b|/\s*mo\b|\bpm\b", t):
        info["period"] = "month"

    elif re.search(r"\byearly\b|\byear\b|annum|annual|\bpa\b|\blpa\b|/\s*yr\b", t):
        info["period"] = "year"

    if info["max"] is not None and info["period"]:
        info["annual_max"] = (
            info["max"] * _PERIOD_TO_ANNUAL[info["period"]]
        )

    return info


# ----------------------------------------------------------------
# LANGGRAPH ERROR ISOLATION
# ----------------------------------------------------------------

def safe_node(
    name: str,
    fallback: Callable[[Exception], Dict[str, Any]],
):
    """
    Wrap a graph node.

    If the node fails, log the exception and return fallback state
    instead of crashing the complete LangGraph workflow.
    """

    def decorator(fn):

        @functools.wraps(fn)
        def wrapper(state):

            try:
                return fn(state)

            except Exception as exc:
                logger.exception("Node '%s' failed", name)

                try:
                    out = dict(fallback(exc) or {})
                except Exception:
                    logger.exception(
                        "Fallback for node '%s' also failed",
                        name,
                    )
                    out = {}

                previous_errors = out.get("errors", [])

                if not isinstance(previous_errors, list):
                    previous_errors = [str(previous_errors)]

                out["errors"] = previous_errors + [
                    f"{name} step failed: {type(exc).__name__}"
                ]

                return out

        return wrapper

    return decorator


# ----------------------------------------------------------------
# STREAMLIT NAVIGATION
# ----------------------------------------------------------------

def go(page_key: str) -> None:
    """Navigate to a page registered in app.py."""

    import streamlit as st

    st.session_state["_goto"] = page_key
    st.rerun()
