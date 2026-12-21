
"""Load the trained model and score a posting.
Never fabricates a prediction.
"""

import logging
from typing import Any, Dict, Optional

import joblib
import numpy as np

import config
from preprocessing import clean_text

logger = logging.getLogger(__name__)

_bundle: Optional[Dict[str, Any]] = None
_load_error: Optional[str] = None

UNAVAILABLE_MSG = (
    "No trained model found. The assessment below uses "
    "company checks and fraud-indicator rules only."
)


def load_bundle(force: bool = False) -> Optional[Dict[str, Any]]:
    global _bundle, _load_error

    if _bundle is not None and not force:
        return _bundle

    if not config.MODEL_PATH.exists():
        _load_error = UNAVAILABLE_MSG
        return None

    try:
        # Only load model files that you trained yourself.
        _bundle = joblib.load(config.MODEL_PATH)
        _load_error = None

    except Exception as exc:
        logger.exception("Model load failed")
        _bundle = None
        _load_error = (
            f"Model file could not be loaded "
            f"({type(exc).__name__}). Retrain the model."
        )

    return _bundle


def is_model_available() -> bool:
    return load_bundle() is not None


def _top_terms(vec, model, X, n: int = 6):
    """Return terms contributing positively to the fake score."""

    try:
        names = vec.get_feature_names_out()
        row = X.tocsr()[0]

        indices = row.indices
        values = row.data

        if hasattr(model, "coef_"):
            contributions = values * model.coef_[0][indices]
        else:
            contributions = (
                values * model.feature_importances_[indices]
            )

        order = np.argsort(contributions)[::-1]

        return [
            str(names[indices[i]])
            for i in order
            if contributions[i] > 0
        ][:n]

    except Exception:
        logger.exception("Could not calculate top terms")
        return []


def predict_text(text: str) -> Dict[str, Any]:

    bundle = load_bundle()

    if bundle is None:
        return {
            "available": False,
            "label": None,
            "confidence": None,
            "fake_score": None,
            "top_terms": [],
            "model_name": None,
            "message": _load_error or UNAVAILABLE_MSG,
        }

    try:
        vec = bundle["vectorizer"]
        model = bundle["model"]
        meta = bundle.get("meta", {})

        cleaned = clean_text(
            text,
            stem=bool(meta.get("stemming", True))
        )

        if not cleaned:
            return {
                "available": False,
                "label": None,
                "confidence": None,
                "fake_score": None,
                "top_terms": [],
                "model_name": meta.get("selected_model"),
                "message": "Not enough text to score.",
            }

        X = vec.transform([cleaned])

        if not hasattr(model, "predict_proba"):
            raise ValueError(
                "The trained model does not support predict_proba."
            )

        probabilities = model.predict_proba(X)[0]
        classes = list(model.classes_)

        if 1 not in classes:
            raise ValueError(
                "Model does not contain the expected fake-job class."
            )

        fake_score = float(probabilities[classes.index(1)])

        label = (
            "Fake"
            if fake_score >= config.ML_FAKE_THRESHOLD
            else "Genuine"
        )

        confidence = (
            fake_score if label == "Fake"
            else 1 - fake_score
        )

        return {
            "available": True,
            "label": label,
            "fake_score": round(fake_score, 4),
            "confidence": round(confidence, 4),
            "top_terms": _top_terms(vec, model, X),
            "model_name": meta.get("selected_model"),
            "message": (
                "Scores come from a model trained on a public "
                "dataset; they are not calibrated fraud probabilities."
            ),
        }

    except Exception as exc:
        logger.exception("Prediction failed")

        return {
            "available": False,
            "label": None,
            "confidence": None,
            "fake_score": None,
            "top_terms": [],
            "model_name": None,
            "message": (
                f"Prediction unavailable: {type(exc).__name__}."
            ),
        }
