"""Agent 2 - ML Prediction: run the trained TF-IDF model, or report honestly that it is unavailable."""
from typing import Any, Dict

from agents.state import JobState
from ml.predict import predict_text
from utils.helpers import safe_node

_FALLBACK = lambda exc: {"ml_result": {  # noqa: E731
    "available": False, "label": None, "confidence": None, "fake_score": None, "top_terms": [],
    "model_name": None, "message": "The ML step failed; the result relies on rules and company checks only."}}


@safe_node("ML Prediction", _FALLBACK)
def ml_prediction_agent(state: JobState) -> Dict[str, Any]:
    return {"ml_result": predict_text(state["job"]["model_text"])}
