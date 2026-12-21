
"""Shared state definition for Fake Job Detector LangGraph."""

from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class JobState(TypedDict, total=False):
    """Stores information shared between all workflow agents."""

    # User information
    user_id: int

    # Input information
    raw_input: Dict[str, Any]
    job: Dict[str, Any]

    # Agent results
    company_result: Dict[str, Any]
    ml_result: Dict[str, Any]
    fraud_result: Dict[str, Any]
    risk_result: Dict[str, Any]
    decision: Dict[str, Any]

    # Final analysis report
    report: Dict[str, Any]

    # Error handling
    errors: List[str]
    fatal_error: Optional[str]

    # Database references
    job_id: Optional[int]
    result_id: Optional[int]
