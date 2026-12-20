"""SQLite data-access layer. Every query is parameterised."""
import json
import logging
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Tuple

import config
from database.models import ROLES, SCHEMA

logger = logging.getLogger(__name__)
_initialised = False


@contextmanager
def get_conn():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    global _initialised
    if _initialised:
        return
    with get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
    _initialised = True
    logger.info("Database ready at %s", config.DB_PATH)


def _rows(rows) -> List[Dict[str, Any]]:
    return [dict(r) for r in rows]


# ============================================================ users
def create_user(name: str, email: str, password_hash: str, role: str = "user") -> Optional[int]:
    """Return new id, or None if the email already exists."""
    if role not in ROLES:
        raise ValueError("invalid role")
    try:
        with get_conn() as conn:
            cur = conn.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?,?)",
                               (name, email.lower(), password_hash, role))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        return None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email.lower(),)).fetchone()
    return dict(row) if row else None


def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT id, name, email, role, created_at FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def list_users() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT u.id, u.name, u.email, u.role, u.created_at,
                   (SELECT COUNT(*) FROM jobs j WHERE j.user_id = u.id) AS analyses
            FROM users u ORDER BY u.id""").fetchall()
    return _rows(rows)


def count_admins() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]


def set_user_role(user_id: int, role: str) -> bool:
    if role not in ROLES:
        return False
    with get_conn() as conn:
        cur = conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
        return cur.rowcount > 0


# ============================================================ analyses
def save_analysis(user_id: int, job: Dict[str, Any], report: Dict[str, Any],
                  verification_details: Dict[str, Any]) -> Tuple[int, int]:
    """Persist job + detection result + verification log in one transaction."""
    ml = report.get("ml", {})
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO jobs (user_id, company_name, job_title, job_description, salary, experience,
                                 location, employment_type, website, company_email)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (user_id, job["company_name"], job["job_title"], job["job_description"], job.get("salary", ""),
             job.get("experience", ""), job.get("location", ""), job.get("employment_type", ""),
             job.get("website", ""), job.get("company_email", "")))
        job_id = cur.lastrowid
        cur = conn.execute(
            """INSERT INTO detection_results (job_id, ml_prediction, ml_confidence, company_status, fraud_indicators,
                                              risk_score, final_classification, explanation, details_json)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (job_id, ml.get("label") or "Unavailable", ml.get("confidence"),
             report["company"].get("status"), json.dumps(report["indicators"]),
             report["risk_score"], report["classification"], "\n".join(report["reasons"]),
             json.dumps(report)))
        result_id = cur.lastrowid
        conn.execute("INSERT INTO verification_logs (job_id, verification_details) VALUES (?,?)",
                     (job_id, json.dumps(verification_details)))
    return job_id, result_id


def list_history(user_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT dr.id AS result_id, j.id AS job_id, j.company_name, j.job_title, dr.ml_prediction,
                   dr.ml_confidence, dr.company_status, dr.risk_score, dr.final_classification, dr.created_at
            FROM detection_results dr JOIN jobs j ON j.id = dr.job_id
            WHERE j.user_id = ? ORDER BY dr.id DESC""", (user_id,)).fetchall()
    return _rows(rows)


def get_detection(result_id: int, user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Return the stored full report. If user_id is given the record must belong to that user."""
    sql = """SELECT dr.id AS result_id, dr.job_id, dr.details_json, dr.created_at, j.user_id
             FROM detection_results dr JOIN jobs j ON j.id = dr.job_id WHERE dr.id = ?"""
    params: List[Any] = [result_id]
    if user_id is not None:
        sql += " AND j.user_id = ?"
        params.append(user_id)
    with get_conn() as conn:
        row = conn.execute(sql, params).fetchone()
    if not row:
        return None
    try:
        report = json.loads(row["details_json"] or "{}")
    except json.JSONDecodeError:
        return None
    report.update({"result_id": row["result_id"], "job_id": row["job_id"], "created_at": row["created_at"]})
    return report


def recent_detections(limit: int = 15) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT dr.id AS result_id, dr.created_at, u.name AS user_name, j.company_name, j.job_title,
                   dr.final_classification, dr.risk_score
            FROM detection_results dr JOIN jobs j ON j.id = dr.job_id JOIN users u ON u.id = j.user_id
            ORDER BY dr.id DESC LIMIT ?""", (limit,)).fetchall()
    return _rows(rows)


def get_stats() -> Dict[str, int]:
    with get_conn() as conn:
        q = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
        return {
            "users": q("SELECT COUNT(*) FROM users"),
            "analyzed": q("SELECT COUNT(*) FROM detection_results"),
            "fake": q("SELECT COUNT(*) FROM detection_results WHERE final_classification='Fake'"),
            "genuine": q("SELECT COUNT(*) FROM detection_results WHERE final_classification='Genuine'"),
            "suspicious": q("SELECT COUNT(*) FROM detection_results WHERE final_classification='Suspicious'"),
            "reports": q("SELECT COUNT(*) FROM reports"),
            "pending_reports": q("SELECT COUNT(*) FROM reports WHERE status='Pending'"),
        }


def daily_counts() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("""SELECT date(created_at) AS day, final_classification AS classification, COUNT(*) AS n
                               FROM detection_results GROUP BY day, classification ORDER BY day""").fetchall()
    return _rows(rows)


def risk_scores() -> List[float]:
    with get_conn() as conn:
        return [r[0] for r in conn.execute("SELECT risk_score FROM detection_results").fetchall()]


# ============================================================ reports
def find_user_job(user_id: int, company_name: str, job_title: str, website: str = "") -> Optional[int]:
    with get_conn() as conn:
        row = conn.execute("""SELECT id FROM jobs WHERE user_id=? AND lower(company_name)=lower(?)
                              AND lower(job_title)=lower(?) AND lower(COALESCE(website,''))=lower(?)
                              ORDER BY id LIMIT 1""", (user_id, company_name, job_title, website or "")).fetchone()
    return row["id"] if row else None


def create_job_stub(user_id: int, company_name: str, job_title: str, description: str,
                    website: str = "", company_email: str = "") -> int:
    """Create a job row for a manual report (no analysis attached)."""
    with get_conn() as conn:
        cur = conn.execute("""INSERT INTO jobs (user_id, company_name, job_title, job_description, website, company_email)
                              VALUES (?,?,?,?,?,?)""",
                           (user_id, company_name, job_title, description or "(no description supplied)",
                            website, company_email))
        return cur.lastrowid


def reportable_jobs(user_id: int) -> List[Dict[str, Any]]:
    """The user's analysed jobs that they have not reported yet."""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT j.id AS job_id, j.company_name, j.job_title, j.created_at, dr.final_classification, dr.risk_score
            FROM jobs j JOIN detection_results dr ON dr.job_id = j.id
            WHERE j.user_id = ? AND NOT EXISTS (SELECT 1 FROM reports r WHERE r.job_id = j.id AND r.user_id = j.user_id)
            ORDER BY j.id DESC""", (user_id,)).fetchall()
    return _rows(rows)


def create_report(job_id: int, user_id: int, reason: str) -> Tuple[bool, str]:
    try:
        with get_conn() as conn:
            owner = conn.execute("SELECT user_id FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not owner or owner["user_id"] != user_id:
                return False, "Job not found."
            conn.execute("INSERT INTO reports (job_id, user_id, report_reason) VALUES (?,?,?)", (job_id, user_id, reason))
        return True, "Report submitted."
    except sqlite3.IntegrityError:
        return False, "You have already reported this job."


def user_reports(user_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("""SELECT r.id, j.company_name, j.job_title, r.report_reason, r.status, r.created_at
                               FROM reports r JOIN jobs j ON j.id = r.job_id WHERE r.user_id = ?
                               ORDER BY r.id DESC""", (user_id,)).fetchall()
    return _rows(rows)


def list_reports(status: Optional[str] = None) -> List[Dict[str, Any]]:
    sql = """SELECT r.id, r.job_id, r.status, r.report_reason, r.admin_note, r.created_at, r.updated_at,
                    u.name AS reporter, u.email AS reporter_email,
                    j.company_name, j.job_title, j.website, j.company_email,
                    dr.id AS result_id, dr.final_classification, dr.risk_score
             FROM reports r JOIN users u ON u.id = r.user_id JOIN jobs j ON j.id = r.job_id
             LEFT JOIN detection_results dr ON dr.job_id = j.id"""
    params: List[Any] = []
    if status and status != "All":
        sql += " WHERE r.status = ?"
        params.append(status)
    sql += " ORDER BY r.id DESC"
    with get_conn() as conn:
        return _rows(conn.execute(sql, params).fetchall())


def update_report(report_id: int, status: str, admin_note: str) -> bool:
    if status not in config.REPORT_STATUSES:
        return False
    with get_conn() as conn:
        cur = conn.execute("UPDATE reports SET status=?, admin_note=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                           (status, admin_note, report_id))
        return cur.rowcount > 0
