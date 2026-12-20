"""Typed state shared by every node of the LangGraph workflow."""
import operator
from typing import Annotated, Any, Dict, List, TypedDict


class JobState(TypedDict, total=False):
    user_id: int
    raw_input: Dict[str, Any]       # validated form data
    job: Dict[str, Any]             # normalised job + extracted features
    ml_result: Dict[str, Any]
    company_result: Dict[str, Any]
    fraud_result: Dict[str, Any]
    risk_result: Dict[str, Any]
    report: Dict[str, Any]          # final, display-ready result
    job_id: int
    result_id: int
    fatal_error: str
    # Parallel branches may both append; the reducer merges them instead of overwriting.
    errors: Annotated[List[str], operator.add]
