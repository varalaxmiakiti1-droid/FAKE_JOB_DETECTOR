
"""Machine learning prediction agent."""

import logging
from typing import Any, Dict

from agents.state import JobState
from utils.helpers import safe_node

logger = logging.getLogger(__name__)


def unavailable_result() -> Dict[str, Any]:
    """Return a standard result when ML prediction is unavailable."""

    return {
        "ml_result": {
            "available": False,
            "prediction": "Unavailable",
            "confidence": None,
            "label": "Unavailable",
            "message": "Machine learning model is unavailable."
        }
    }


@safe_node(
    "ML Prediction",
    lambda exc: unavailable_result()
)
def ml_prediction_agent(
    state: JobState
) -> Dict[str, Any]:
    """Predict whether a job posting contains fake-job signals."""

    job = state.get("job", {})

    if not isinstance(job, dict) or not job:
        logger.warning("No valid job data received by ML agent.")
        return unavailable_result()

    try:
        # predict.py is in the project root.
        from predict import predict_text

        job_text = " ".join([
            str(job.get("company_name", "")),
            str(job.get("job_title", "")),
            str(job.get("job_description", "")),
            str(job.get("location", "")),
            str(job.get("employment_type", ""))
        ]).strip()

        if not job_text:
            return unavailable_result()

        result = predict_text(job_text)

        if result is None:
            raise ValueError("ML model returned an empty prediction.")

        if isinstance(result, dict):
            prediction = result.get(
                "prediction",
                result.get("label", "Unavailable")
            )
            confidence = result.get("confidence")
            model_name = result.get("model_name", "ML Classifier")
            message = result.get(
                "message",
                "Prediction completed successfully."
            )
        else:
            prediction = result
            confidence = None
            model_name = "ML Classifier"
            message = "Prediction completed successfully."

        prediction = str(prediction).strip()

        if not prediction:
            raise ValueError("Prediction label is empty.")

        if confidence is not None:
            try:
                confidence = float(confidence)
                if not 0 <= confidence <= 1:
                    confidence = None
            except (TypeError, ValueError):
                confidence = None

        ml_result = {
            "available": True,
            "prediction": prediction,
            "label": prediction,
            "confidence": confidence,
            "model_name": model_name,
            "message": message
        }

        logger.info("ML prediction completed: %s", prediction)

        return {"ml_result": ml_result}

    except Exception:
        logger.exception("ML prediction failed.")
        return unavailable_result()
