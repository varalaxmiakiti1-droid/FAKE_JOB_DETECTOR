"""Load the trained model and score a posting. Never fabricates a prediction."""
import logging
from typing import Any, Dict, Optional

import joblib
import numpy as np

import config
from ml.preprocessing import clean_text

logger = logging.getLogger(__name__)
_bundle: Optional[Dict[str, Any]] = None
_load_error: Optional[str] = None

UNAVAILABLE_MSG = ("No trained model found. Run `python -m ml.train_model` with the EMSCAD CSV in data/. "
                   "The assessment below uses company checks and fraud-indicator rules only.")


def load_bundle(force: bool = False) -> Optional[Dict[str, Any]]:
    global _bundle, _load_error
    if _bundle is not None and not force:
        return _bundle
    if not config.MODEL_PATH.exists():
        _load_error = UNAVAILABLE_MSG
        return None
    try:
        # joblib uses pickle: only load model files you trained yourself.
        _bundle = joblib.load(config.MODEL_PATH)
        _load_error = None
    except Exception as exc:  # noqa: BLE001
        logger.exception("Model load failed")
        _bundle, _load_error = None, f"Model file could not be loaded ({type(exc).__name__}). Retrain the model."
    return _bundle


def is_model_available() -> bool:
    return load_bundle() is not None


def _top_terms(vec, model, X, n: int = 6):
    """Terms in THIS posting that push the score toward 'fake' (LR: coefficient x tf-idf; RF: importance)."""
    try:
        names = vec.get_feature_names_out()
        row = X.tocsr()[0]
        idx, vals = row.indices, row.data
        if hasattr(model, "coef_"):
            contrib = vals * model.coef_[0][idx]
        else:
            contrib = vals * model.feature_importances_[idx]
        order = np.argsort(contrib)[::-1]
        return [str(names[idx[i]]) for i in order if contrib[i] > 0][:n]
    except Exception:  # noqa: BLE001
        return []


def predict_text(text: str) -> Dict[str, Any]:
    bundle = load_bundle()
    if bundle is None:
        return {"available": False, "label": None, "confidence": None, "fake_score": None,
                "top_terms": [], "model_name": None, "message": _load_error or UNAVAILABLE_MSG}
    vec, model, meta = bundle["vectorizer"], bundle["model"], bundle.get("meta", {})
    cleaned = clean_text(text, stem=bool(meta.get("stemming", True)))
    if not cleaned:
        return {"available": False, "label": None, "confidence": None, "fake_score": None, "top_terms": [],
                "model_name": meta.get("selected_model"), "message": "Not enough text to score."}
    X = vec.transform([cleaned])
    proba = model.predict_proba(X)[0]
    fake_score = float(proba[list(model.classes_).index(1)])
    label = "Fake" if fake_score >= config.ML_FAKE_THRESHOLD else "Genuine"
    return {
        "available": True,
        "label": label,
        "fake_score": round(fake_score, 4),                                   # raw model score for class 'fraudulent'
        "confidence": round(fake_score if label == "Fake" else 1 - fake_score, 4),  # certainty in the label it chose
        "top_terms": _top_terms(vec, model, X),
        "model_name": meta.get("selected_model"),
        "message": "Scores come from a model trained on a public dataset; they are not calibrated fraud probabilities.",
    }
