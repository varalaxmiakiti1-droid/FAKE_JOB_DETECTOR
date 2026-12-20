"""Agent 6 - Final Decision: classify, explain and recommend. An optional LLM only rewords the facts."""
from typing import Any, Dict, List

from agents.state import JobState
from utils.helpers import safe_node
from utils.llm_client import generate_explanation
from utils.risk_calculator import classify

DISCLAIMER = ("This is an automated, estimated screening score based on text patterns and basic company checks. "
              "It is not proof of fraud or of legitimacy. Always verify an employer independently.")

_REC_BY_INDICATOR = {
    "FEE_REQUEST": "Do not pay any fee, deposit or 'refundable' amount to get a job. Stop engaging if money is requested.",
    "OVERPAYMENT": "Never deposit a cheque/advance and forward money to anyone - this is a classic scam.",
    "SENSITIVE_FINANCIAL": "Never share bank, card, UPI, PIN or OTP details with a recruiter.",
    "SENSITIVE_ID": "Do not send ID documents (national ID, passport, tax numbers) until you have verified the employer and hold a formal offer.",
    "OFFPLATFORM_CONTACT": "Insist on communicating through the company's official email or careers portal, not messaging apps.",
    "SHORT_LINK": "Do not click shortened links in job messages; ask for the full official URL.",
    "FREE_EMAIL_CONTACT": "Ask for contact from an official company-domain email and confirm it on the company's own website.",
    "EMAIL_INCONSISTENT": "Confirm which email address is genuinely used by the company's HR team.",
    "URGENCY": "Take your time - pressure to act immediately is a manipulation tactic.",
    "SALARY_UNREALISTIC": "Compare the pay with similar roles on trusted salary sites; unusually high pay for little experience is a bait signal.",
    "SALARY_EXTREME": "Compare the pay with similar roles on trusted salary sites.",
}
_GENERAL = [
    "Find the company's official website or careers page yourself (do not use links from the offer) and confirm this job is listed there.",
    "Search the company name together with 'scam' or 'reviews', and check the recruiter's profile on a professional network.",
    "Be wary of any process that skips interviews or moves quickly to payment or personal documents.",
]
_REPORT = "If you believe it is a scam, report it to the job platform and to your country's cybercrime or consumer-fraud reporting service."


def _recommendations(classification: str, indicators: List[Dict[str, Any]], company: Dict[str, Any]) -> List[str]:
    recs, seen = [], set()
    for ind in indicators:
        r = _REC_BY_INDICATOR.get(ind["id"])
        if r and r not in seen:
            recs.append(r); seen.add(r)
    if any(s["status"] == "bad" and "Email vs website" in s["signal"] for s in company.get("signals", [])):
        recs.append("The email domain does not match the company website - contact the company via the number/email listed on its official site.")
    if classification == "Fake":
        recs.insert(0, "Do not proceed. Do not pay, share documents or click links from this offer.")
    elif classification == "Suspicious":
        recs.insert(0, "Pause and verify before sharing anything. Treat requests for money or documents as red flags.")
    else:
        recs.insert(0, "No strong red flags were found, but keep verifying the employer before sharing personal documents.")
    recs += _GENERAL
    if classification != "Genuine":
        recs.append(_REPORT)
    return recs


def _reasons(ml, company, indicators, risk, rule) -> List[str]:
    out = [f"Risk score {risk['score']}/100 ({risk['level']} risk). {rule}"]
    if ml.get("available"):
        out.append(f"ML model ({(ml.get('model_name') or 'model').replace('_', ' ')}) predicts '{ml['label']}' "
                   f"with model confidence {ml['confidence']:.0%}; raw fraud-class score {ml['fake_score']:.2f} (uncalibrated).")
    else:
        out.append("ML model was not used: " + (ml.get("message") or "unavailable."))
    out.append(f"Company check: {company.get('status')} - {company.get('summary')}")
    for ind in indicators[:6]:
        ev = f" (e.g. “{ind['evidence'][0]}”)" if ind.get("evidence") else ""
        out.append(f"[{ind['severity']}] {ind['title']}: {ind['explanation']}{ev}")
    if not indicators:
        out.append("No rule-based fraud indicators were triggered.")
    return out


@safe_node("Final Decision", lambda exc: {"fatal_error": "Final decision step failed."})
def final_decision_agent(state: JobState) -> Dict[str, Any]:
    if state.get("fatal_error") or not state.get("risk_result"):
        return {"fatal_error": state.get("fatal_error") or "No risk result available."}
    job, ml = state["job"], state.get("ml_result") or {"available": False}
    company = state.get("company_result") or {}
    indicators = (state.get("fraud_result") or {}).get("indicators", [])
    risk = state["risk_result"]

    classification, rule = classify(risk["score"], ml, indicators)
    reasons = _reasons(ml, company, indicators, risk, rule)

    narrative = generate_explanation({  # structured facts only - no description text, emails or names
        "classification": classification, "risk_score": risk["score"], "risk_level": risk["level"],
        "ml_available": ml.get("available"), "ml_label": ml.get("label"), "ml_confidence": ml.get("confidence"),
        "company_status": company.get("status"),
        "indicators": [{"title": i["title"], "severity": i["severity"]} for i in indicators[:8]],
    })

    report = {
        "job": {k: job.get(k, "") for k in ("company_name", "job_title", "salary", "experience", "location",
                                            "employment_type", "website", "company_email")},
        "classification": classification, "classification_rule": rule,
        "risk_score": risk["score"], "risk_level": risk["level"],
        "breakdown": risk["breakdown"], "breakdown_notes": risk["notes"],
        "ml": ml, "company": company, "indicators": indicators,
        "reasons": reasons, "narrative": narrative,
        "recommendations": _recommendations(classification, indicators, company),
        "errors": list(state.get("errors", [])), "disclaimer": DISCLAIMER,
    }
    return {"report": report}
