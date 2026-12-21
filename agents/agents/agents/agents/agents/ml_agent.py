
"""Machine learning prediction agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


@safe_node("ML Prediction", lambda exc: {
    "ml_result": {
        "available": False,
        "prediction": "Unavailable",
        "confidence": None
    }
})
def ml_prediction_agent(state: JobState) -> Dict[str, Any]:
    """Run the trained ML model when available."""

    job = state.get("job", {})

    try:
        from ml.predict import predict_job

        prediction = predict_job(job)

        return {
            "ml_result": {
                "available": True,
                "prediction": prediction,
                "confidence": None
            }
        }

    except (ImportError, AttributeError, FileNotFoundError):
        logger.warning("ML prediction model is not configured.")

        return {
            "ml_result": {
                "available": False,
                "prediction": "Unavailable",
                "confidence": None
            }
        }
