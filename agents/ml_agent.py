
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

    job = state.get("job", {})

    try:
        from ml.predict import predict_job

        result = predict_job(job)

        # Support both string predictions and structured model results.
        if isinstance(result, dict):
            prediction = result.get(
                "prediction",
                result.get("label", "Unavailable")
            )
            confidence = result.get("confidence")
        else:
            prediction = result
            confidence = None

        if prediction is None:
            raise ValueError("The ML model returned an empty prediction.")

        return {
            "ml_result": {
                "available": True,
                "prediction": prediction,
                "confidence": confidence
            }
        }

    except (ImportError, AttributeError, FileNotFoundError, ValueError):
        logger.exception("ML model is not configured or prediction failed.")

        return {
            "ml_result": {
                "available": False,
                "prediction": "Unavailable",
                "confidence": None
            }
        }

    except Exception:
        logger.exception("Unexpected ML prediction error.")

        return {
            "ml_result": {
                "available": False,
                "prediction": "Unavailable",
                "confidence": None
            }
        }
