
"""LangGraph workflow for Fake Job Detector."""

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

logger = logging.getLogger(__name__)

_compiled = None


def route_after_extraction(
    state: JobState,
) -> Union[str, List[str]]:
    """Route the workflow after input extraction."""

    if state.get("fatal_error") or not state.get("job"):
        return END

    return ["ml_prediction", "company_verification"]


def route_after_decision(state: JobState) -> str:
    """Decide whether the report should be saved."""

    if state.get("report") and not state.get("fatal_error"):
        return "save_results"

    return END


def save_results(state: JobState) -> Dict[str, Any]:
    """Save completed analysis to the database."""

    report = dict(state.get("report") or {})

    if not report:
        return {
            "errors": ["No report available to save."]
        }

    verification = {
        "company": state.get("company_result", {}),
        "ml_available": report.get("ml", {}).get(
            "available", False
        ),
        "errors": state.get("errors", []),
    }

    try:
        job_id, result_id = db.save_analysis(
            state["user_id"],
            state["job"],
            report,
            verification,
        )

        report.update({
            "job_id": job_id,
            "result_id": result_id,
            "saved": True,
        })

        return {
            "report": report,
            "job_id": job_id,
            "result_id": result_id,
        }

    except Exception:
        logger.exception("Could not save analysis")

        report["saved"] = False
        report.setdefault("errors", []).append(
            "Result could not be saved to your history."
        )

        return {
            "report": report,
            "errors": [
                "Save Results step failed: database error"
            ],
        }


def build_graph():
    """Build and compile the LangGraph workflow."""

    graph = StateGraph(JobState)

    graph.add_node("extract", extraction_agent)
    graph.add_node("ml_prediction", ml_prediction_agent)
    graph.add_node(
        "company_verification",
        company_verification_agent,
    )
    graph.add_node("fraud_detection", fraud_detection_agent)
    graph.add_node("risk_assessment", risk_assessment_agent)
    graph.add_node("final_decision", final_decision_agent)
    graph.add_node("save_results", save_results)

    graph.add_edge(START, "extract")

    graph.add_conditional_edges(
        "extract",
        route_after_extraction,
        [
            "ml_prediction",
            "company_verification",
            END,
        ],
    )

    # Both parallel branches must finish before fraud detection.
    graph.add_edge(
        ["ml_prediction", "company_verification"],
        "fraud_detection",
    )

    graph.add_edge(
        "fraud_detection",
        "risk_assessment",
    )

    graph.add_edge(
        "risk_assessment",
        "final_decision",
    )

    graph.add_conditional_edges(
        "final_decision",
        route_after_decision,
        ["save_results", END],
    )

    graph.add_edge("save_results", END)

    return graph.compile()


def get_graph():
    """Return the compiled graph, creating it only once."""

    global _compiled

    if _compiled is None:
        _compiled = build_graph()

    return _compiled


def run_analysis(
    user_id: int,
    form_data: Dict[str, Any],
) -> Dict[str, Any]:
    """Run the complete fake job detection workflow."""

    try:
        if not isinstance(form_data, dict):
            return {
                "error": "Invalid job details provided."
            }

        if not user_id:
            return {
                "error": "Please log in before analyzing a job."
            }

        normalized_data = dict(form_data)

        # Support both description field names.
        description = (
            normalized_data.get("job_description")
            or normalized_data.get("description")
            or ""
        )

        normalized_data["job_description"] = description
        normalized_data["description"] = description

        # Required fields are checked here.
        required_fields = [
            "company_name",
            "job_title",
            "job_description",
            "location",
            "employment_type",
        ]

        for field in required_fields:
            value = normalized_data.get(field)

            if not isinstance(value, str) or not value.strip():
                return {
                    "error": (
                        f"Missing required field: "
                        f"{field.replace('_', ' ')}."
                    )
                }

        initial_state = {
            "user_id": user_id,
            "raw_input": normalized_data,
            "errors": [],
        }

        result = get_graph().invoke(initial_state)

        if result.get("fatal_error"):
            return {
                "error": result["fatal_error"]
            }

        report = result.get("report")

        if not isinstance(report, dict) or not report:
            return {
                "error": "Analysis did not produce a report."
            }

        return report

    except Exception:
        logger.exception("Workflow crashed")

        return {
            "error": (
                "The analysis could not be completed. "
                "Please try again."
            )
        }
