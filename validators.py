"""Input validation and SSRF-safe HTTP fetching."""
import ipaddress
import logging
import re
import socket
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests

import config

logger = logging.getLogger(__name__)

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,63}|xn--[a-z0-9\-]{2,59})$"
)
SECOND_LEVEL_TLDS = {"co.uk", "org.uk", "ac.uk", "gov.uk", "co.in", "net.in", "org.in", "ac.in", "gov.in",
                     "com.au", "net.au", "org.au", "co.nz", "com.br", "co.jp", "com.sg", "co.za", "com.mx"}
URL_SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "goo.gl", "cutt.ly", "rb.gy", "is.gd", "shorturl.at",
                  "ow.ly", "buff.ly", "tiny.cc", "rebrand.ly"}
FREE_SITE_BUILDERS = {"wixsite.com", "blogspot.com", "weebly.com", "wordpress.com", "github.io",
                      "000webhostapp.com", "sites.google.com", "webflow.io", "carrd.co", "netlify.app"}

EMPLOYMENT_TYPES = config.EMPLOYMENT_TYPES


# ---------------------------------------------------------------- simple validators
def is_valid_email(email: str) -> bool:
    return bool(email) and len(email) <= 254 and bool(EMAIL_RE.match(email))


def is_valid_domain(host: str) -> bool:
    return bool(host) and bool(DOMAIN_RE.match(host.lower()))


def is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address((host or "").strip("[]"))
        return True
    except ValueError:
        return False


def registrable_domain(host: str) -> str:
    parts = (host or "").lower().strip(".").split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in SECOND_LEVEL_TLDS:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else (host or "").lower()


def email_domain(email: str) -> str:
    return email.split("@", 1)[1].lower() if email and "@" in email else ""


def normalize_url(raw: Optional[str]) -> Optional[str]:
    """Return a clean http(s) URL, or None if invalid. Never fetches anything."""
    raw = (raw or "").strip()
    if not raw or len(raw) > 2048 or re.search(r"[\s<>\"'`]", raw):
        return None
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", raw):
        raw = "https://" + raw
    try:
        p = urlparse(raw)
        port = p.port  # may raise ValueError
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or p.username or p.password:
        return None
    host = (p.hostname or "").lower()
    if not (is_valid_domain(host) or is_ip_literal(host)):
        return None
    if port is not None and not (1 <= port <= 65535):
        return None
    return p._replace(fragment="").geturl()


def validate_password(password: str) -> List[str]:
    errs = []
    if len(password or "") < config.MIN_PASSWORD_LENGTH:
        errs.append(f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters.")
    if not re.search(r"[A-Za-z]", password or "") or not re.search(r"\d", password or ""):
        errs.append("Password must contain at least one letter and one digit.")
    if len(password or "") > 128:
        errs.append("Password is too long (max 128 characters).")
    return errs


def validate_name(name: str) -> bool:
    return 2 <= len((name or "").strip()) <= 80


def clean_text(value: Any, max_len: int) -> str:
    value = "" if value is None else str(value)
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)  # strip control chars
    return value.strip()[:max_len]


def validate_job_form(data: Dict[str, Any]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Return (cleaned, errors). `errors` maps field -> message; empty means valid."""
    c = {
        "company_name": clean_text(data.get("company_name"), 120),
        "job_title": clean_text(data.get("job_title"), 120),
        "job_description": clean_text(data.get("job_description"), 10_000),
        "salary": clean_text(data.get("salary"), 80),
        "experience": clean_text(data.get("experience"), 80),
        "location": clean_text(data.get("location"), 120),
        "website": clean_text(data.get("website"), 300),
        "company_email": clean_text(data.get("company_email"), 254).lower(),
        "employment_type": clean_text(data.get("employment_type"), 30),
    }
    e: Dict[str, str] = {}
    if len(c["company_name"]) < 2:
        e["company_name"] = "Company name is required (min 2 characters)."
    if len(c["job_title"]) < 3:
        e["job_title"] = "Job title is required (min 3 characters)."
    if len(c["job_description"]) < 40:
        e["job_description"] = "Job description is required (min 40 characters) so the analysis has enough to work with."
    if len(c["location"]) < 2:
        e["location"] = "Job location is required."
    if c["employment_type"] not in EMPLOYMENT_TYPES:
        e["employment_type"] = "Select a valid employment type."
    if c["website"] and not normalize_url(c["website"]):
        e["website"] = "Website is not a valid http(s) URL / domain."
    if c["company_email"] and not is_valid_email(c["company_email"]):
        e["company_email"] = "Company email address is not valid."
    return c, e


# ---------------------------------------------------------------- SSRF-safe fetching
def _check_host_public(host: str) -> Optional[str]:
    """Return an error string if host resolves to anything non-public, else None."""
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return "Domain could not be resolved (DNS lookup failed)."
    if not infos:
        return "Domain could not be resolved."
    for info in infos:
        ip_text = info[4][0].split("%")[0]
        try:
            addr = ipaddress.ip_address(ip_text)
        except ValueError:
            return "Invalid address returned by DNS."
        if addr.version == 6 and addr.ipv4_mapped:
            addr = addr.ipv4_mapped
        if not addr.is_global:
            return "Blocked: address is private, loopback, link-local or otherwise non-public."
    return None


def safe_get(url: str) -> Dict[str, Any]:
    """GET a public web page with SSRF protections, timeouts, a size cap and re-validated redirects."""
    result: Dict[str, Any] = {"ok": False, "status_code": None, "final_url": url, "content_type": "",
                              "text": "", "truncated": False, "redirects": 0, "error": None}
    deadline = time.monotonic() + config.HTTP_TOTAL_TIMEOUT
    current = url
    try:
        for hop in range(config.MAX_REDIRECTS + 1):
            norm = normalize_url(current)
            if not norm:
                result["error"] = "Blocked: not a valid public web address."
                return result
            p = urlparse(norm)
            port = p.port or (443 if p.scheme == "https" else 80)
            if port not in (80, 443):
                result["error"] = "Blocked: only ports 80/443 are allowed."
                return result
            err = _check_host_public(p.hostname)
            if err:
                result["error"] = err
                return result
            with requests.get(norm, headers={"User-Agent": config.HTTP_USER_AGENT, "Accept": "text/html,*/*;q=0.5"},
                              timeout=(config.HTTP_CONNECT_TIMEOUT, config.HTTP_READ_TIMEOUT),
                              stream=True, allow_redirects=False) as r:
                result["final_url"] = norm
                result["status_code"] = r.status_code
                if r.status_code in (301, 302, 303, 307, 308):
                    loc = r.headers.get("Location")
                    if not loc:
                        result["error"] = "Redirect without a destination."
                        return result
                    current = urljoin(norm, loc)
                    result["redirects"] = hop + 1
                    continue
                ctype = r.headers.get("Content-Type", "").lower()
                result["content_type"] = ctype
                if any(k in ctype for k in ("text/", "html", "xml")):
                    body = bytearray()
                    for chunk in r.iter_content(8192):
                        body.extend(chunk)
                        if len(body) >= config.MAX_RESPONSE_BYTES:
                            result["truncated"] = True
                            break
                        if time.monotonic() > deadline:
                            result["truncated"] = True
                            break
                    try:
                        result["text"] = bytes(body).decode(r.encoding or "utf-8", errors="replace")
                    except LookupError:
                        result["text"] = bytes(body).decode("utf-8", errors="replace")
                result["ok"] = r.status_code < 400
                if not result["ok"]:
                    result["error"] = f"HTTP {r.status_code}"
                return result
        result["error"] = "Too many redirects."
    except requests.exceptions.SSLError:
        result["error"] = "SSL certificate error."
    except requests.exceptions.Timeout:
        result["error"] = "Request timed out."
    except requests.exceptions.ConnectionError:
        result["error"] = "Could not connect to the website."
    except requests.exceptions.RequestException as exc:
        result["error"] = f"Request failed ({type(exc).__name__})."
    return result
