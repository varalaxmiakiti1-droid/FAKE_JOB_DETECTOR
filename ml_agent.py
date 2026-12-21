
"""Agent 2 - ML Prediction: run the trained TF-IDF model,
or report honestly that it is unavailable.
"""

from typing import Any, Dict

from agents.state import JobState
from predict import predict_text
from utils.helpers import safe_node


def _fallback(exc: Exception) -> Dict[str, Any]:
    return {
        "ml_result": {
            "available": False,
            "label": None,
            "confidence": None,
            "fake_score": None,
            "top_terms": [],
            "model_name": None,
            "message": (
                "The ML step failed; the result relies on "
                "rules and company checks only."
            ),
        }
    }


@safe_node("ML Prediction", _fallback)
def ml_prediction_agent(state: JobState) -> Dict[str, Any]:
    job = state.get("job", {})

    model_text = job.get("model_text", "")

    if not model_text:
        return {
            "ml_result": {
                "available": False,
                "label": None,
                "confidence": None,
                "fake_score": None,
                "top_terms": [],
                "model_name": None,
                "message": "No job text available for ML prediction.",
            }
        }

    return {
        "ml_result": predict_text(model_text)
    }
