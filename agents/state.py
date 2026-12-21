
"""Shared state definition for Fake Job Detector LangGraph."""

from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class JobState(TypedDict, total=False):
    """Stores information shared between all agents."""

    user_id: int

    raw_input: Dict[str, Any]

    job: Dict[str, Any]

    company_result: Dict[str, Any]

    ml_result: Dict[str, Any]

    fraud_result: Dict[str, Any]

    risk_result: Dict[str, Any]

    decision: Dict[str, Any]

    report: Dict[str, Any]

    errors: List[str]

    fatal_error: Optional[str]

    job_id: Optional[int]

    result_id: Optional[int]
