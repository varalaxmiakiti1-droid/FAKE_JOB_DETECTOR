"""Shared helpers: logging, PII redaction, salary parsing, node-safety wrapper, navigation."""
import functools
import logging
import re
from logging.handlers import RotatingFileHandler
from typing import Any, Callable, Dict, Optional

import config

logger = logging.getLogger(__name__)

SEVERITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
SEVERITY_ICON = {"Critical": "🔴", "High": "🟠", "Medium": "🟡", "Low": "🔵"}

FREE_EMAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.in", "yahoo.co.in", "ymail.com", "hotmail.com",
    "outlook.com", "live.com", "msn.com", "aol.com", "icloud.com", "me.com", "protonmail.com",
    "proton.me", "mail.com", "gmx.com", "zoho.com", "rediffmail.com", "yandex.com", "mail.ru",
    "inbox.com", "tutanota.com", "fastmail.com",
}
DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com", "tempmail.com", "temp-mail.org",
    "throwawaymail.com", "yopmail.com", "sharklasers.com", "trashmail.com", "getnada.com",
}

_setup_done = False


def setup_logging() -> None:
    """Configure console + rotating file logging once per process."""
    global _setup_done
    if _setup_done:
        return
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)
    try:
        fh = RotatingFileHandler(config.LOG_DIR / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
    except OSError:  # read-only filesystem etc.
        pass
    _setup_done = True


# ---------------------------------------------------------------- PII
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().\-]{8,}\d)(?!\d)")
_LONG_ID = re.compile(r"\b\d{9,19}\b")


def redact_pii(text: str) -> str:
    """Mask emails, phone numbers and long digit strings (cards, IDs) before any external call/log."""
    if not text:
        return ""
    text = _EMAIL.sub("[email]", text)
    text = _PHONE.sub("[phone]", text)
    return _LONG_ID.sub("[number]", text)


# ---------------------------------------------------------------- salary parsing
_MULT = {"k": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "lpa": 1e5,
         "m": 1e6, "million": 1e6, "crore": 1e7, "cr": 1e7}
_PERIOD_TO_ANNUAL = {"hour": 2080, "day": 260, "week": 52, "month": 12, "year": 1}


def parse_salary(text: Optional[str]) -> Dict[str, Any]:
    """Best-effort parse of a free-text salary. Returns None fields when unsure (never guesses)."""
    info: Dict[str, Any] = {"raw": text or "", "currency": None, "min": None, "max": None,
                            "period": None, "annual_max": None}
    if not text:
        return info
    t = text.lower()
    if re.search(r"₹|\brs\.?\b|\binr\b|\blpa\b|\blakh|\blac", t):
        info["currency"] = "INR"
    elif "$" in t or "usd" in t:
        info["currency"] = "USD"
    elif "€" in t or re.search(r"\beur\b", t):
        info["currency"] = "EUR"
    elif "£" in t or re.search(r"\bgbp\b", t):
        info["currency"] = "GBP"

    values = []
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(?:(k|lakhs?|lacs?|lpa|million|crore|cr|m)(?![a-z]))?", t):
        try:
            num = float(m.group(1).replace(",", ""))
        except ValueError:
            continue
        values.append(num * _MULT.get(m.group(2) or "", 1))
    values = [v for v in values if v > 0]
    if values:
        info["min"], info["max"] = min(values), max(values)

    if re.search(r"\bhour|/\s*hr\b|\bper hr\b|\bhourly", t):
        info["period"] = "hour"
    elif re.search(r"\bday\b|\bdaily|/\s*day", t):
        info["period"] = "day"
    elif re.search(r"\bweek", t):
        info["period"] = "week"
    elif re.search(r"month|/\s*mo\b|\bpm\b|\bp\.m\b", t):
        info["period"] = "month"
    elif re.search(r"year|annum|annual|\bpa\b|\blpa\b|/\s*yr", t):
        info["period"] = "year"
    if info["max"] and info["period"]:
        info["annual_max"] = info["max"] * _PERIOD_TO_ANNUAL[info["period"]]
    return info


# ---------------------------------------------------------------- LangGraph error isolation
def safe_node(name: str, fallback: Callable[[Exception], Dict[str, Any]]):
    """Wrap a graph node so an exception becomes a logged error + fallback state, never a crash."""
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(state):
            try:
                return fn(state)
            except Exception as exc:  # noqa: BLE001 - deliberate isolation boundary
                logger.exception("Node '%s' failed", name)
                out = dict(fallback(exc))
                out["errors"] = [f"{name} step failed: {type(exc).__name__}"]
                return out
        return wrapper
    return decorator


# ---------------------------------------------------------------- Streamlit navigation
def go(page_key: str) -> None:
    """Request navigation to a page registered in app.py, then rerun."""
    import streamlit as st
    st.session_state["_goto"] = page_key
    st.rerun()
