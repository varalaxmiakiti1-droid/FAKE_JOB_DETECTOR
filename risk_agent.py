"""Agent 5 - Risk Assessment: combine ML, company and fraud results into a 0-100 screening score."""
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node
from utils.risk_calculator import calculate_risk


@safe_node("Risk Assessment", lambda exc: {"fatal_error": "Risk assessment failed."})
def risk_assessment_agent(state: JobState) -> Dict[str, Any]:
    ml = state.get("ml_result") or {"available": False}
    company = state.get("company_result") or {"risk": 30, "status": "Unverified"}
    indicators = (state.get("fraud_result") or {}).get("indicators", [])
    return {"risk_result": calculate_risk(ml, company, indicators)}
