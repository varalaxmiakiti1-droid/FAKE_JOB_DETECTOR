"""Train and compare Logistic Regression vs Random Forest on a labelled job-posting CSV.

Usage:  python -m ml.train_model [--data data/fake_job_postings.csv]

Leakage controls: duplicates removed before the split; the TF-IDF vectoriser is fitted ONLY on training
data (inside a Pipeline, also inside every CV fold); model selection uses cross-validation on the training
split, so the held-out test set is touched once, for reporting.
"""
import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
from ml.preprocessing import clean_text, load_dataset, stemming_available  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("train")


def make_pipeline(kind: str, seed: int) -> Pipeline:
    tfidf = TfidfVectorizer(max_features=15_000, ngram_range=(1, 2), min_df=3, max_df=0.9,
                            sublinear_tf=True, stop_words="english")
    if kind == "logistic_regression":
        clf = LogisticRegression(max_iter=2000, class_weight="balanced", C=2.0, solver="liblinear", random_state=seed)
    else:
        clf = RandomForestClassifier(n_estimators=250, class_weight="balanced_subsample", min_samples_leaf=2,
                                     n_jobs=-1, random_state=seed)
    return Pipeline([("tfidf", tfidf), ("clf", clf)])


def evaluate(pipe: Pipeline, X, y) -> dict:
    pred = pipe.predict(X)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "precision": round(float(precision_score(y, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y, pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y, pred, zero_division=0)), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=config.DATASET_PATH)
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    try:
        raw_text, y = load_dataset(args.data)
    except (FileNotFoundError, ValueError) as exc:
        logger.error("%s", exc)
        return 1
    if y.nunique() < 2 or y.sum() < 10:
        logger.error("Dataset needs at least 10 fraudulent and some genuine postings to train.")
        return 1

    stem = stemming_available()
    logger.info("Cleaning %d postings (stemming=%s)...", len(raw_text), stem)
    X = raw_text.map(lambda t: clean_text(t, stem=stem))

    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=args.test_size, stratify=y, random_state=args.seed)
    logger.info("Train %d / Test %d | fraudulent share: train %.1f%% test %.1f%%",
                len(X_tr), len(X_te), 100 * y_tr.mean(), 100 * y_te.mean())

    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=args.seed)
    results, fitted = {}, {}
    for kind in ("logistic_regression", "random_forest"):
        logger.info("Cross-validating %s...", kind)
        pipe = make_pipeline(kind, args.seed)
        cv_f1 = cross_val_score(pipe, X_tr, y_tr, cv=cv, scoring="f1")
        pipe.fit(X_tr, y_tr)
        metrics = evaluate(pipe, X_te, y_te)
        metrics["cv_f1_mean"] = round(float(np.mean(cv_f1)), 4)
        results[kind], fitted[kind] = metrics, pipe
        logger.info("%s | CV F1 %.3f | test %s", kind, metrics["cv_f1_mean"],
                    {k: v for k, v in metrics.items() if k in ("accuracy", "precision", "recall", "f1")})

    best = max(results, key=lambda k: results[k]["cv_f1_mean"])  # chosen on CV, NOT on the test set
    pipe = fitted[best]
    meta = {
        "selected_model": best,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset_file": args.data.name,
        "n_train": int(len(X_tr)), "n_test": int(len(X_te)),
        "fraud_share_train": round(float(y_tr.mean()), 4),
        "stemming": stem,
        "results": results,
        "note": ("Metrics are on a held-out split of the supplied dataset only. They do NOT measure accuracy on "
                 "real-world postings, which differ in style, language and scam tactics. Model output is an "
                 "uncalibrated score, not a probability of fraud."),
    }
    config.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"vectorizer": pipe.named_steps["tfidf"], "model": pipe.named_steps["clf"], "meta": meta},
                config.MODEL_PATH)
    config.METRICS_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    logger.info("Selected %s. Saved model to %s and metrics to %s", best, config.MODEL_PATH, config.METRICS_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
