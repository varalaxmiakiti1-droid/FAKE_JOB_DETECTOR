"""Text cleaning and dataset loading. The SAME clean_text() is used for training and prediction."""
import html
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Tuple

import pandas as pd

logger = logging.getLogger(__name__)

try:  # PorterStemmer needs no downloaded corpora
    from nltk.stem import PorterStemmer
    _STEMMER = PorterStemmer()
except Exception:  # noqa: BLE001
    _STEMMER = None

TEXT_COLUMNS = ["title", "company_profile", "description", "requirements", "benefits"]
LABEL_COLUMN = "fraudulent"

_TAG = re.compile(r"<[^>]+>")
_URL = re.compile(r"(?:https?://|www\.)\S+", re.I)
_EMAIL = re.compile(r"\S+@\S+\.\S+")
_NON_ALPHA = re.compile(r"[^a-z\s]")
_WS = re.compile(r"\s+")


@lru_cache(maxsize=200_000)
def _stem(word: str) -> str:
    return _STEMMER.stem(word) if _STEMMER else word


def stemming_available() -> bool:
    return _STEMMER is not None


def clean_text(text, stem: bool = True) -> str:
    """Lower-case, strip HTML, replace URLs/emails with marker tokens, keep letters only, optionally stem."""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return ""
    t = html.unescape(str(text)).lower()
    t = _TAG.sub(" ", t)
    t = _EMAIL.sub(" emailtoken ", t)
    t = _URL.sub(" urltoken ", t)
    t = _NON_ALPHA.sub(" ", t)
    t = _WS.sub(" ", t).strip()
    if stem and _STEMMER:
        t = " ".join(_stem(w) for w in t.split())
    return t


def build_text(df: pd.DataFrame) -> pd.Series:
    cols = [c for c in TEXT_COLUMNS if c in df.columns]
    return df[cols].fillna("").astype(str).agg(" ".join, axis=1)


def load_dataset(path: Path) -> Tuple[pd.Series, pd.Series]:
    """Load an EMSCAD-compatible CSV and return (raw_text, label). Handles missing values, duplicates."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {path}.\n"
            "Download the EMSCAD 'Real / Fake Job Posting Prediction' CSV (fake_job_postings.csv) and place it there, "
            "or pass --data /path/to/file.csv. A compatible CSV needs a 'description' column and a 0/1 "
            f"'{LABEL_COLUMN}' column; 'title', 'company_profile', 'requirements', 'benefits' are used if present."
        )
    df = pd.read_csv(path)
    missing = [c for c in (LABEL_COLUMN, "description") if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required column(s): {missing}")
    df = df.dropna(subset=[LABEL_COLUMN])
    df[LABEL_COLUMN] = pd.to_numeric(df[LABEL_COLUMN], errors="coerce")
    df = df[df[LABEL_COLUMN].isin([0, 1])]
    text = build_text(df)
    keep = text.str.strip().str.len() > 20
    df, text = df[keep], text[keep]
    # Drop exact duplicate postings BEFORE splitting so identical rows cannot land in both train and test.
    before = len(df)
    dedup = ~text.duplicated(keep="first")
    df, text = df[dedup], text[dedup]
    logger.info("Loaded %d rows (%d duplicates removed)", len(df), before - len(df))
    return text.reset_index(drop=True), df[LABEL_COLUMN].astype(int).reset_index(drop=True)
