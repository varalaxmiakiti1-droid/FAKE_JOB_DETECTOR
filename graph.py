"""LangGraph workflow:

START -> extract -> [ml_prediction || company_verification] -> fraud_detection
      -> risk_assessment -> final_decision -> save_results -> END

* ML and company verification run in parallel (same super-step).
* Conditional routing: invalid input short-circuits to END; nothing is saved without a result.
* Every node is wrapped in safe_node, so one failing step degrades the result instead of crashing the run.
"""
import logging
from typing import Any, Dict, List, Union

from langgraph.graph import END, START, StateGraph

from agents.company_agent import company_verification_agent
from agents.decision_agent import final_decision_agent
from agents.extraction_agent import extraction_agent
from agents.fraud_agent import fraud_detection_agent
from agents.ml_agent import ml_prediction_agent
from agents.risk_agent import risk_assessment_agent
from agents.state import JobState
from database import db
from utils.helpers import safe_node

logger = logging.getLogger(__name__)
_compiled = None


def route_after_extraction(state: JobState) -> Union[str, List[str]]:
    if state.get("fatal_error") or not state.get("job"):
        return END
    return ["ml_prediction", "company_verification"]      # fan-out -> parallel execution


def route_after_decision(state: JobState) -> str:
    return "save_results" if state.get("report") and not state.get("fatal_error") else END


@safe_node("Save Results", lambda exc: {})
def save_results(state: JobState) -> Dict[str, Any]:
    report = dict(state["report"])
    verification = {"company": state.get("company_result"), "ml_available": report["ml"].get("available"),
                    "errors": state.get("errors", [])}
    try:
        job_id, result_id = db.save_analysis(state["user_id"], state["job"], report, verification)
    except Exception:  # noqa: BLE001 - still show the analysis even if persistence fails
        logger.exception("Could not save analysis")
        report["errors"] = report.get("errors", []) + ["Result could not be saved to your history."]
        report["saved"] = False
        return {"report": report, "errors": ["Save Results step failed: database error"]}
    report.update({"job_id": job_id, "result_id": result_id, "saved": True})
    return {"report": report, "job_id": job_id, "result_id": result_id}


def build_graph():
    g = StateGraph(JobState)
    g.add_node("extract", extraction_agent)
    g.add_node("ml_prediction", ml_prediction_agent)
    g.add_node("company_verification", company_verification_agent)
    g.add_node("fraud_detection", fraud_detection_agent)
    g.add_node("risk_assessment", risk_assessment_agent)
    g.add_node("final_decision", final_decision_agent)
    g.add_node("save_results", save_results)

    g.add_edge(START, "extract")
    g.add_conditional_edges("extract", route_after_extraction, ["ml_prediction", "company_verification", END])
    g.add_edge(["ml_prediction", "company_verification"], "fraud_detection")   # join: waits for both
    g.add_edge("fraud_detection", "risk_assessment")
    g.add_edge("risk_assessment", "final_decision")
    g.add_conditional_edges("final_decision", route_after_decision, ["save_results", END])
    g.add_edge("save_results", END)
    return g.compile()


def get_graph():
    global _compiled
    if _compiled is None:
        _compiled = build_graph()
    return _compiled


def run_analysis(user_id: int, form_data: Dict[str, Any]) -> Dict[str, Any]:
    """Run the full workflow. Returns the final state (check 'fatal_error' / 'report')."""
    try:
        return get_graph().invoke({"user_id": user_id, "raw_input": form_data, "errors": []})
    except Exception:  # noqa: BLE001
        logger.exception("Workflow crashed")
        return {"fatal_error": "The analysis could not be completed. Please try again.", "errors": []}
