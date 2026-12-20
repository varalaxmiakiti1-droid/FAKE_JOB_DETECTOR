"""Agent 3 - Company Verification, itself a small LangGraph sub-graph:
validate_inputs -> (probe_website) -> analyze.

It gathers *signals*. A reachable website never makes a company "verified"."""
import logging
import re
from typing import Any, Dict, List, Optional, TypedDict
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from langgraph.graph import END, START, StateGraph

from agents.state import JobState
from utils.helpers import DISPOSABLE_EMAIL_DOMAINS, FREE_EMAIL_DOMAINS, safe_node
from utils.validators import (FREE_SITE_BUILDERS, URL_SHORTENERS, email_domain, is_ip_literal, is_valid_email,
                              normalize_url, registrable_domain, safe_get)

logger = logging.getLogger(__name__)

GENERIC_NAMES = {"confidential", "private company", "reputed company", "leading company", "mnc", "a company",
                 "top company", "well known company", "multinational company", "hidden", "undisclosed"}
NAME_STOP = {"pvt", "ltd", "inc", "llc", "limited", "private", "corp", "corporation", "company", "co", "the",
             "and", "group", "solutions", "services", "technologies", "technology", "india", "global"}


class CompanyState(TypedDict, total=False):
    job: Dict[str, Any]
    checks: Dict[str, Any]
    website: Dict[str, Any]
    result: Dict[str, Any]


def _sig(signal: str, status: str, detail: str) -> Dict[str, str]:
    return {"signal": signal, "status": status, "detail": detail}  # status: ok | warn | bad | info


# ------------------------------------------------------------------ node 1
def validate_inputs(state: CompanyState) -> Dict[str, Any]:
    job = state["job"]
    url = normalize_url(job.get("website"))
    host = urlparse(url).hostname if url else None
    email = job.get("company_email") or ""
    e_dom = email_domain(email) if is_valid_email(email) else ""
    checks = {
        "website_given": bool(job.get("website")), "url": url, "host": host,
        "url_valid": bool(url), "host_is_ip": bool(host and is_ip_literal(host)),
        "site_domain": registrable_domain(host) if host else "",
        "email_given": bool(email), "email_valid": bool(e_dom), "email_domain": e_dom,
        "email_free": e_dom in FREE_EMAIL_DOMAINS, "email_disposable": e_dom in DISPOSABLE_EMAIL_DOMAINS,
        "name_generic": job.get("company_name", "").strip().lower() in GENERIC_NAMES,
    }
    checks["email_matches_site"] = bool(
        checks["site_domain"] and e_dom and registrable_domain(e_dom) == checks["site_domain"])
    checks["shortener"] = bool(host and registrable_domain(host) in URL_SHORTENERS)
    checks["site_builder"] = bool(host and registrable_domain(host) in FREE_SITE_BUILDERS)
    return {"checks": checks}


def route_after_validate(state: CompanyState) -> str:
    c = state["checks"]
    return "probe_website" if c["url_valid"] and not c["shortener"] else "analyze"


# ------------------------------------------------------------------ node 2
def probe_website(state: CompanyState) -> Dict[str, Any]:
    url, name = state["checks"]["url"], state["job"].get("company_name", "")
    site: Dict[str, Any] = {"probed": True}
    try:
        res = safe_get(url)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Website probe crashed")
        return {"website": {"probed": True, "reachable": False, "error": f"Probe failed ({type(exc).__name__})"}}
    site.update({"reachable": res["ok"], "status_code": res["status_code"], "error": res["error"],
                 "final_url": res["final_url"], "redirects": res["redirects"], "https": res["final_url"].startswith("https://")})
    final_host = urlparse(res["final_url"]).hostname or ""
    site["redirected_to_other_domain"] = bool(
        final_host and registrable_domain(final_host) != state["checks"]["site_domain"])
    if res["ok"] and res["text"]:
        # Parsed as inert text only; nothing from the page is executed or rendered.
        soup = BeautifulSoup(res["text"], "html.parser")
        title = (soup.title.string or "").strip()[:160] if soup.title and soup.title.string else ""
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        page_text = re.sub(r"\s+", " ", soup.get_text(" ")).lower()[:30_000]
        links = " ".join((a.get("href") or "") + " " + a.get_text(" ") for a in soup.find_all("a", limit=300)).lower()
        tokens = [t for t in re.findall(r"[a-z0-9]{3,}", name.lower()) if t not in NAME_STOP]
        found = [t for t in tokens if t in page_text or t in title.lower()]
        site.update({"title": title, "word_count": len(page_text.split()),
                     "name_tokens_found": len(found), "name_tokens_total": len(tokens),
                     "has_contact_or_about": bool(re.search(r"contact|about|careers|team", links))})
    return {"website": site}


# ------------------------------------------------------------------ node 3
def analyze(state: CompanyState) -> Dict[str, Any]:
    c, w, job = state["checks"], state.get("website") or {}, state["job"]
    sig: List[Dict[str, str]] = []
    risk = 0

    # --- website
    if not c["website_given"]:
        sig.append(_sig("Website", "warn", "No company website was provided.")); risk += 25
    elif not c["url_valid"]:
        sig.append(_sig("Website", "bad", "The website address is not a valid URL.")); risk += 30
    else:
        if c["shortener"]:
            sig.append(_sig("Website", "bad", "The 'website' is a link-shortener, which hides the real destination (not opened).")); risk += 25
        elif c["host_is_ip"]:
            sig.append(_sig("Website", "bad", "The website is a raw IP address, not a normal domain name.")); risk += 25
        else:
            sig.append(_sig("Website format", "ok", f"Valid domain: {c['host']}"))
        if c["site_builder"]:
            sig.append(_sig("Hosting", "warn", "Site uses a free site-builder subdomain; any company name can be claimed there.")); risk += 10
        if w.get("probed"):
            if w.get("reachable"):
                sig.append(_sig("Reachability", "info", f"Website responded (HTTP {w['status_code']}). Being online is not proof the company is real."))
                if not w.get("https"):
                    sig.append(_sig("HTTPS", "warn", "Site is not served over HTTPS.")); risk += 8
                if w.get("redirected_to_other_domain"):
                    sig.append(_sig("Redirect", "warn", "The site redirects to a different domain than the one given.")); risk += 10
                if w.get("name_tokens_total"):
                    if w["name_tokens_found"] == 0:
                        sig.append(_sig("Company name on site", "warn", "The company name was not found on the website's pages/title.")); risk += 10
                    else:
                        sig.append(_sig("Company name on site", "ok", "The company name appears on the website."))
                if w.get("has_contact_or_about") is False:
                    sig.append(_sig("Site content", "warn", "No contact/about/careers links were found on the page.")); risk += 5
            else:
                sig.append(_sig("Reachability", "warn", f"Website could not be checked: {w.get('error') or 'no response'}.")); risk += 15
        elif c["shortener"]:
            sig.append(_sig("Reachability", "info", "Not opened because it is a shortened link."))

    # --- email
    if not c["email_given"]:
        sig.append(_sig("Email", "warn", "No company email was provided.")); risk += 10
    elif not c["email_valid"]:
        sig.append(_sig("Email", "bad", "The email address is not valid.")); risk += 20
    else:
        if c["email_disposable"]:
            sig.append(_sig("Email provider", "bad", f"{c['email_domain']} is a disposable-mail domain.")); risk += 30
        elif c["email_free"]:
            sig.append(_sig("Email provider", "warn", f"Uses a free provider ({c['email_domain']}) rather than a company domain.")); risk += 22
        else:
            sig.append(_sig("Email provider", "ok", f"Uses a non-free domain ({c['email_domain']})."))
        if c["url_valid"] and not c["email_free"] and not c["email_disposable"]:
            if c["email_matches_site"]:
                sig.append(_sig("Email vs website", "ok", "The email domain matches the website domain."))
            else:
                sig.append(_sig("Email vs website", "bad", f"Email domain ({c['email_domain']}) does not match the website ({c['site_domain']}).")); risk += 25
        elif c["url_valid"] and c["email_free"]:
            sig.append(_sig("Email vs website", "bad", "A company website was given but the contact email is not on its domain.")); risk += 5

    if c["name_generic"]:
        sig.append(_sig("Company name", "bad", "The company name is generic/anonymous.")); risk += 20

    risk = min(risk, 100)
    if not c["website_given"] and not c["email_given"]:
        status = "Insufficient information"
    elif risk >= 45:
        status = "Concerns found"
    elif risk <= 15 and w.get("reachable") and c["email_matches_site"]:
        status = "Some consistent signals (not verified)"
    else:
        status = "Unverified"

    bad = [s["detail"] for s in sig if s["status"] in ("bad", "warn")]
    summary = {
        "Insufficient information": "No website or email was supplied, so nothing about the company could be checked.",
        "Concerns found": "Several company signals raise concerns: " + " ".join(bad[:3]),
        "Some consistent signals (not verified)": "Website and email signals are consistent, but this does NOT verify "
                                                  "that the company exists or that this job is real.",
        "Unverified": "The company could not be verified from the available signals. " + " ".join(bad[:2]),
    }[status]
    return {"result": {"status": status, "risk": risk, "signals": sig, "summary": summary.strip(),
                       "website": {k: w.get(k) for k in ("reachable", "status_code", "final_url", "title", "https", "error")} if w else {},
                       "website_url": c["url"], "email_domain": c["email_domain"]}}


_graph = None


def _build():
    g = StateGraph(CompanyState)
    g.add_node("validate_inputs", validate_inputs)
    g.add_node("probe_website", probe_website)
    g.add_node("analyze", analyze)
    g.add_edge(START, "validate_inputs")
    g.add_conditional_edges("validate_inputs", route_after_validate, ["probe_website", "analyze"])
    g.add_edge("probe_website", "analyze")
    g.add_edge("analyze", END)
    return g.compile()


_FALLBACK = lambda exc: {"company_result": {  # noqa: E731
    "status": "Unverified", "risk": 30, "website": {}, "website_url": None, "email_domain": "",
    "signals": [_sig("Verification", "warn", "The company check could not be completed.")],
    "summary": "The company check failed, so the company is treated as unverified."}}


@safe_node("Company Verification", _FALLBACK)
def company_verification_agent(state: JobState) -> Dict[str, Any]:
    global _graph
    if _graph is None:
        _graph = _build()
    out = _graph.invoke({"job": state["job"]})
    return {"company_result": out["result"]}
