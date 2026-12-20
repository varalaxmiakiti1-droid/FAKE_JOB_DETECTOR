"""Agent 4 - Fraud Indicator Detection: transparent rule engine returning severity + explanation."""
import re
from typing import Any, Dict, List

import config
from agents.state import JobState
from utils.helpers import FREE_EMAIL_DOMAINS, SEVERITY_ORDER, safe_node

_NEG = re.compile(r"(?:\bno\b|\bnot\b|\bwithout\b|\bnever\b|\bfree of\b|\bzero\b|n't)[^.\n]{0,25}$", re.I)
_SENS_FIN = r"bank account|account number|credit card|debit card|card number|cvv|otp|one[- ]time password|net ?banking|upi (?:pin|id)|atm pin|routing number"
_SENS_ID = r"aadh?aar|pan card|passport|ssn|social security|driver'?s licen[cs]e|national id|id proof|scanned copy"
_ASK = r"(?:send|share|provide|submit|give|enter|email|whatsapp|upload|need|require[sd]?)"

RULES: List[Dict[str, Any]] = [
    dict(id="FEE_REQUEST", category="Fees", severity="Critical", negatable=True,
         title="Asks the candidate to pay money",
         why="Legitimate employers do not charge candidates for applications, training, equipment, security deposits or background checks.",
         patterns=[r"\b(?:registration|application|processing|training|joining|security|verification|admin(?:istration)?|interview|kit|document|onboarding|refundable)\s+(?:fee|fees|charge|charges|deposit|amount)\b",
                   r"\bpay\s+(?:a\s+|an\s+|the\s+)?(?:small\s+|nominal\s+)?(?:fee|deposit|amount|charges?)\b",
                   r"\b(?:wire|transfer|send|deposit)\s+(?:the\s+|some\s+)?(?:money|funds|payment)\b",
                   r"\b(?:purchase|buy)\s+(?:your\s+own\s+|a\s+)?(?:kit|laptop|equipment|software|starter pack|uniform)\b",
                   r"\b(?:western union|moneygram|gift cards?|bitcoin payment)\b"]),
    dict(id="OVERPAYMENT", category="Fees", severity="High", negatable=False,
         title="Cheque / advance-payment pattern",
         why="Sending you a cheque or advance and asking you to forward money is a well-known scam pattern.",
         patterns=[r"\b(?:we will|we'll|will)\s+(?:send|mail|issue)\s+you\s+a\s+(?:cheque|check|advance)\b",
                   r"\b(?:advance|upfront)\s+(?:payment|cheque|check)\b"]),
    dict(id="SENSITIVE_FINANCIAL", category="Sensitive data", severity="Critical", negatable=True,
         title="Requests banking or card details",
         why="Never give bank, card, UPI or OTP details to a recruiter; they are not needed to apply.",
         patterns=[rf"\b{_ASK}\b[^.\n]{{0,80}}?\b(?:{_SENS_FIN})\b"]),
    dict(id="SENSITIVE_ID", category="Sensitive data", severity="High", negatable=True,
         title="Requests ID documents or identity numbers up front",
         why="Genuine employers collect ID documents only after a formal offer, through official HR channels.",
         patterns=[rf"\b{_ASK}\b[^.\n]{{0,80}}?\b(?:{_SENS_ID})\b"]),
    dict(id="SALARY_GUARANTEE", category="Salary", severity="High", negatable=True,
         title="Guaranteed income or returns",
         why="Real jobs pay agreed salaries; promises of guaranteed earnings or returns signal a scheme.",
         patterns=[r"\b(?:guaranteed|assured)\s+(?:income|salary|earnings?|payout|returns?|profit|job)\b",
                   r"\bdouble your (?:money|income)\b"]),
    dict(id="SALARY_HYPE", category="Salary", severity="Medium", negatable=True,
         title="Unrealistic earnings pitch",
         why="Language like 'easy money' or 'unlimited earning' is typical of scam postings.",
         patterns=[r"\b(?:easy|quick|fast)\s+money\b", r"\bget rich\b", r"\bunlimited\s+(?:earning|income)s?\b",
                   r"\bearn\s+(?:up to\s+)?(?:[$₹€£]|rs\.?|inr|usd)?\s?\d[\d,]*\s*(?:k|lakhs?)?\s*(?:/|per|a|every)?\s*(?:day|daily|week|weekly)\b",
                   r"\bpassive income\b", r"\bearn from home\b"]),
    dict(id="URGENCY", category="Pressure", severity="Medium", negatable=False,
         title="Urgent hiring pressure",
         why="Scammers rush candidates so they skip verification.",
         patterns=[r"\burgent(?:ly)?\s+(?:hiring|required|requirement|vacanc\w+)\b", r"\bimmediate\s+joining\b",
                   r"\bapply\s+(?:immediately|now|today)\b", r"\blimited\s+(?:slots|vacancies|seats|positions)\b",
                   r"\bhurry\b", r"\bact now\b", r"\blast chance\b", r"\boffer (?:expires|valid)\b", r"\bonly\s+\d+\s+(?:seats|slots|positions)\b"]),
    dict(id="TOO_GOOD", category="Suspicious description", severity="Medium", negatable=True,
         title="Offer looks too easy or too good",
         why="Hiring without interview, 'no skills needed' or 100% selection claims do not match real recruitment.",
         patterns=[r"\b(?:no|without)\s+interview\b", r"\b(?:hired|selected)\s+(?:instantly|immediately|directly)\b",
                   r"\b100\s*%\s*(?:job\s+)?(?:guarantee|placement|selection|assured)\b",
                   r"\bno\s+(?:qualifications?|skills?)\s+(?:needed|required|necessary)\b",
                   r"\bjust\s+(?:like|share|click|type|copy)\b", r"\b(?:captcha|ad posting|copy[- ]paste|form filling)\s+(?:job|work)s?\b"]),
    dict(id="OFFPLATFORM_CONTACT", category="Contact", severity="Medium", negatable=False,
         title="Pushes you to a messaging app",
         why="Real recruiters use official email and company channels; moving to WhatsApp/Telegram avoids a paper trail.",
         patterns=[r"\b(?:whatsapp|telegram|signal|wechat)\b"]),
    dict(id="SHORT_LINK", category="Contact", severity="Medium", negatable=False,
         title="Contains shortened links",
         why="Shortened links hide where they lead and are common in phishing.",
         patterns=[r"\b(?:bit\.ly|tinyurl\.com|t\.co|goo\.gl|cutt\.ly|rb\.gy|is\.gd|shorturl\.at)/\S+"]),
]
_COMPILED = [(r, [re.compile(p, re.I) for p in r["patterns"]]) for r in RULES]
_GENERIC_NAME = re.compile(r"\b(?:confidential|reputed|leading|well[- ]known|top|undisclosed|multinational)\b", re.I)


def _ind(rule_id, category, severity, title, why, evidence=None) -> Dict[str, Any]:
    return {"id": rule_id, "category": category, "severity": severity, "title": title,
            "explanation": why, "evidence": evidence or []}


def _salary_checks(job: Dict[str, Any]) -> List[Dict[str, Any]]:
    out, info = [], job.get("salary_info") or {}
    cur, annual = info.get("currency"), info.get("annual_max")
    if not (cur and annual):
        return out
    extreme = config.EXTREME_SALARY_LIMIT.get(cur)
    entry = config.ENTRY_LEVEL_SALARY_LIMIT.get(cur)
    shown = f"{info['raw']} (≈ {annual:,.0f} {cur}/year)"
    if extreme and annual > extreme:
        out.append(_ind("SALARY_EXTREME", "Salary", "High", "Extremely high salary",
                        "The advertised pay is far above typical ranges. Treat very large figures with caution.", [shown]))
    elif entry and job.get("entry_level") and annual > entry:
        out.append(_ind("SALARY_UNREALISTIC", "Salary", "High", "Unrealistic salary for an entry-level role",
                        "High pay with little or no experience required is a common bait tactic.", [shown]))
    return out


def _style_checks(desc: str) -> List[Dict[str, Any]]:
    out, letters = [], [c for c in desc if c.isalpha()]
    if len(letters) >= 100 and sum(c.isupper() for c in letters) / len(letters) > 0.35:
        out.append(_ind("SHOUTING", "Unprofessional", "Low", "Excessive capital letters",
                        "Professional postings rarely use heavy ALL-CAPS text."))
    if desc.count("!") >= 4:
        out.append(_ind("EXCLAMATIONS", "Unprofessional", "Low", "Many exclamation marks",
                        "Hype-heavy punctuation is more common in scam postings than in professional ones."))
    if len(re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", desc)) >= 6:
        out.append(_ind("EMOJI_HEAVY", "Unprofessional", "Low", "Heavy emoji use",
                        "Heavy emoji use is unusual in formal job descriptions."))
    return out


@safe_node("Fraud Detection", lambda exc: {"fraud_result": {"indicators": [], "failed": True}})
def fraud_detection_agent(state: JobState) -> Dict[str, Any]:
    job = state["job"]
    text = f"{job['job_title']}\n{job['job_description']}\n{job.get('salary', '')}"
    found: List[Dict[str, Any]] = []

    for rule, patterns in _COMPILED:
        evidence: List[str] = []
        for pat in patterns:
            for m in pat.finditer(text):
                if rule["negatable"] and _NEG.search(text[max(0, m.start() - 40):m.start()]):
                    continue  # e.g. "no registration fee"
                snippet = re.sub(r"\s+", " ", m.group(0))[:90]
                if snippet.lower() not in (e.lower() for e in evidence):
                    evidence.append(snippet)
                if len(evidence) >= 3:
                    break
        if evidence:
            found.append(_ind(rule["id"], rule["category"], rule["severity"], rule["title"], rule["why"], evidence))

    found += _salary_checks(job)
    found += _style_checks(job["job_description"])

    free = [e for e in job.get("description_emails", []) if e.split("@")[-1] in FREE_EMAIL_DOMAINS]
    if free:
        found.append(_ind("FREE_EMAIL_CONTACT", "Contact", "Medium", "Description asks you to contact a free-mail address",
                          "Companies normally hire from their own email domain, not free consumer mail.", free[:2]))
    cem = job.get("company_email", "")
    others = [e for e in job.get("description_emails", []) if cem and e != cem and e.split("@")[-1] != cem.split("@")[-1]]
    if others:
        found.append(_ind("EMAIL_INCONSISTENT", "Contact", "Medium", "Different email addresses in the posting",
                          "The contact email in the description differs from the company email provided.", others[:2]))

    # Missing / vague company details
    if _GENERIC_NAME.fullmatch(job["company_name"].strip()) or job["company_name"].strip().lower() in {"mnc", "a company", "private company"}:
        found.append(_ind("GENERIC_COMPANY", "Missing details", "Medium", "Generic or anonymous company name",
                          "A real employer names itself; anonymous names make verification impossible.", [job["company_name"]]))
    if not job.get("website") and not job.get("company_email"):
        found.append(_ind("NO_CONTACT", "Missing details", "Low", "No company website or email",
                          "Without any verifiable contact channel you cannot confirm who is hiring."))
    if job["word_count"] < 25:
        found.append(_ind("THIN_DESCRIPTION", "Missing details", "Medium", "Very short job description",
                          "Genuine postings usually describe duties, requirements and the company."))
    elif job["word_count"] < 50:
        found.append(_ind("THIN_DESCRIPTION", "Missing details", "Low", "Brief job description",
                          "The description is thin on specifics."))
    if not job.get("salary") and not job.get("experience"):
        found.append(_ind("NO_TERMS", "Missing details", "Low", "No salary or experience information",
                          "Missing basic terms makes it harder to judge the offer."))

    found.sort(key=lambda i: SEVERITY_ORDER[i["severity"]])
    return {"fraud_result": {"indicators": found, "rules_checked": len(RULES) + 8}}
