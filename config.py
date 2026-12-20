"""Central configuration. Tunables live here or can be overridden in .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return float(default)


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return int(default)


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


APP_NAME = "Fake Job Offer Detector"

# ---------- Paths ----------
DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "data" / "fake_jobs.db"))
DATASET_PATH = Path(os.getenv("DATASET_PATH", BASE_DIR / "data" / "fake_job_postings.csv"))
MODEL_PATH = BASE_DIR / "models" / "job_model.joblib"
METRICS_PATH = BASE_DIR / "models" / "metrics.json"
LOG_DIR = BASE_DIR / "logs"

# ---------- Bootstrap admin ----------
ADMIN_NAME = os.getenv("ADMIN_NAME", "Administrator")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip().lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

# ---------- LLM (optional, explanation only) ----------
LLM_ENABLED = _bool("LLM_ENABLED", False)
LLM_API_URL = os.getenv("LLM_API_URL", "https://api.openai.com/v1/chat/completions")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_TIMEOUT = _int("LLM_TIMEOUT", 20)

# ---------- Safe HTTP ----------
HTTP_CONNECT_TIMEOUT = _float("HTTP_CONNECT_TIMEOUT", 4)
HTTP_READ_TIMEOUT = _float("HTTP_READ_TIMEOUT", 6)
HTTP_TOTAL_TIMEOUT = _float("HTTP_TOTAL_TIMEOUT", 12)
MAX_RESPONSE_BYTES = _int("MAX_RESPONSE_BYTES", 500_000)
MAX_REDIRECTS = _int("MAX_REDIRECTS", 3)
HTTP_USER_AGENT = "FakeJobDetector/1.0 (+screening tool; read-only)"

# ---------- Auth ----------
PBKDF2_ITERATIONS = _int("PBKDF2_ITERATIONS", 390_000)
MAX_LOGIN_ATTEMPTS = _int("MAX_LOGIN_ATTEMPTS", 5)
LOGIN_LOCKOUT_SECONDS = _int("LOGIN_LOCKOUT_SECONDS", 60)
MIN_PASSWORD_LENGTH = 8

# ---------- ML ----------
ML_FAKE_THRESHOLD = _float("ML_FAKE_THRESHOLD", 0.5)      # fake_score >= this -> "Fake"
SUSPICIOUS_ML_MIN = _float("SUSPICIOUS_ML_MIN", 0.35)     # fake_score >= this -> at least "Suspicious"

# ---------- Risk scoring (all configurable) ----------
# score = ML_WEIGHT * fake_score + COMPANY_WEIGHT * company_risk/100 + min(sum(severity points), FRAUD_CAP)
ML_WEIGHT = _float("ML_WEIGHT", 35)
COMPANY_WEIGHT = _float("COMPANY_WEIGHT", 25)
FRAUD_CAP = _float("FRAUD_CAP", 40)
SEVERITY_POINTS = {"Low": 4, "Medium": 8, "High": 15, "Critical": 25}
RISK_MEDIUM_MIN = _int("RISK_MEDIUM_MIN", 30)   # 0-29 Low
RISK_HIGH_MIN = _int("RISK_HIGH_MIN", 60)       # 30-59 Medium, 60-100 High

# Annualised salary above which an ENTRY-LEVEL offer is treated as unrealistic.
ENTRY_LEVEL_SALARY_LIMIT = {"INR": 3_000_000, "USD": 150_000, "EUR": 130_000, "GBP": 110_000}
# Annualised salary above which ANY offer in this form is treated as extreme.
EXTREME_SALARY_LIMIT = {"INR": 15_000_000, "USD": 500_000, "EUR": 450_000, "GBP": 400_000}

EMPLOYMENT_TYPES = ["Full-time", "Part-time", "Contract", "Internship", "Freelance", "Temporary", "Other"]
REPORT_STATUSES = ["Pending", "Under Review", "Confirmed Fraud", "Dismissed"]
