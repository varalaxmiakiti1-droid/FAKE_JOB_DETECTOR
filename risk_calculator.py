"""Transparent, configurable risk scoring and classification rules (all knobs live in config.py)."""
from collections import Counter
from typing import Any, Dict, List, Tuple

import config


def risk_level(score: float) -> str:
    if score < config.RISK_MEDIUM_MIN:
        return "Low"
    if score < config.RISK_HIGH_MIN:
        return "Medium"
    return "High"


def calculate_risk(ml: Dict[str, Any], company: Dict[str, Any], indicators: List[Dict[str, Any]]) -> Dict[str, Any]:
    """score = ML_WEIGHT*fake_score + COMPANY_WEIGHT*company_risk + min(sum(severity points), FRAUD_CAP).
    If the ML model is unavailable its weight is removed and the remaining factors are rescaled to 0-100."""
    ml_ok = bool(ml.get("available")) and ml.get("fake_score") is not None
    ml_pts = config.ML_WEIGHT * float(ml["fake_score"]) if ml_ok else 0.0
    comp_pts = config.COMPANY_WEIGHT * float(company.get("risk", 0)) / 100.0
    raw_fraud = sum(config.SEVERITY_POINTS.get(i["severity"], 0) for i in indicators)
    fraud_pts = min(raw_fraud, config.FRAUD_CAP)

    scale, notes = 1.0, []
    if not ml_ok:
        scale = 100.0 / (config.COMPANY_WEIGHT + config.FRAUD_CAP)
        notes.append("ML model unavailable: its weight was removed and the other factors rescaled to 0-100.")

    breakdown = []
    if ml_ok:
        breakdown.append({"factor": "ML model score", "points": round(ml_pts, 1), "max": config.ML_WEIGHT,
                          "detail": f"Model score for 'fraudulent' = {ml['fake_score']:.2f}"})
    breakdown.append({"factor": "Company verification", "points": round(comp_pts * scale, 1),
                      "max": round(config.COMPANY_WEIGHT * scale, 1),
                      "detail": f"Company risk signals = {company.get('risk', 0)}/100 ({company.get('status', 'n/a')})"})
    capped = " (capped)" if raw_fraud > config.FRAUD_CAP else ""
    breakdown.append({"factor": "Fraud indicators", "points": round(fraud_pts * scale, 1),
                      "max": round(config.FRAUD_CAP * scale, 1),
                      "detail": f"{len(indicators)} indicator(s), {raw_fraud} severity points{capped}"})

    score = round(min(max((ml_pts + comp_pts + fraud_pts) * scale, 0.0), 100.0), 1)
    return {"score": score, "level": risk_level(score), "breakdown": breakdown, "notes": notes,
            "ml_used": ml_ok, "raw_fraud_points": raw_fraud}


def classify(score: float, ml: Dict[str, Any], indicators: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Return (classification, rule that fired). Rules are deliberately simple and auditable:

    Fake       score >= RISK_HIGH_MIN AND corroboration (ML says fake, or >=1 Critical, or >=2 High indicators)
    Suspicious score >= RISK_MEDIUM_MIN, or any Critical/High indicator, or ML score >= SUSPICIOUS_ML_MIN
    Genuine    everything else (i.e. no strong red flags found - NOT proof of legitimacy)
    """
    sev = Counter(i["severity"] for i in indicators)
    ml_fake = bool(ml.get("available")) and ml.get("label") == "Fake"
    ml_score = ml.get("fake_score") if ml.get("available") else None
    if score >= config.RISK_HIGH_MIN and (ml_fake or sev["Critical"] >= 1 or sev["High"] >= 2):
        return "Fake", "High risk score with corroborating evidence (ML fake / critical / multiple high indicators)."
    if score >= config.RISK_MEDIUM_MIN:
        return "Suspicious", "Risk score is in the medium-or-higher range without enough corroboration to call it fake."
    if sev["Critical"] or sev["High"]:
        return "Suspicious", "At least one critical or high-severity fraud indicator was found."
    if ml_score is not None and ml_score >= config.SUSPICIOUS_ML_MIN:
        return "Suspicious", "The ML model score is elevated."
    return "Genuine", "No strong red flags were found. This is not proof the offer is legitimate."
