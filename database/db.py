
"""Database connection and CRUD operations for Fake Job Detector."""

import json
import logging
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, Optional, Tuple

import config
from database.models import SCHEMA

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------
# DATABASE CONNECTION
# ----------------------------------------------------------------

@contextmanager
def get_conn():
    """Open and safely manage a SQLite database connection."""

    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(config.DB_PATH))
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


def init_db():
    """Create database tables if they do not exist."""

    with get_conn() as conn:
        conn.executescript(SCHEMA)


# ----------------------------------------------------------------
# USER MANAGEMENT
# ----------------------------------------------------------------

def create_user(
    name: str,
    email: str,
    password_hash: str,
    role: str = "user",
):
    """Create a new user account."""

    if role not in ("user", "admin"):
        return None

    if not name or not email or not password_hash:
        return None

    with get_conn() as conn:

        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()

        if existing:
            return None

        try:
            cursor = conn.execute(
                """
                INSERT INTO users (
                    name,
                    email,
                    password_hash,
                    role
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    name.strip(),
                    email.strip().lower(),
                    password_hash,
                    role,
                ),
            )

            return cursor.lastrowid

        except sqlite3.IntegrityError:
            return None


def get_user_by_email(email: str):
    """Get user details using email."""

    if not email:
        return None

    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()

        return dict(row) if row else None


def list_users():
    """List users with their analysis counts."""

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                u.id,
                u.name,
                u.email,
                u.role,
                u.created_at,
                COUNT(j.id) AS analyses
            FROM users u
            LEFT JOIN jobs j ON j.user_id = u.id
            GROUP BY u.id
            ORDER BY u.created_at DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def count_admins():
    """Count administrator accounts."""

    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role = 'admin'
            """
        ).fetchone()

        return row["total"]


def set_user_role(user_id: int, role: str) -> bool:
    """Change a user's role."""

    if role not in ("user", "admin"):
        return False

    with get_conn() as conn:
        cursor = conn.execute(
            """
            UPDATE users
            SET role = ?
            WHERE id = ?
            """,
            (role, user_id),
        )

        return cursor.rowcount > 0


# ----------------------------------------------------------------
# JOB ANALYSIS
# ----------------------------------------------------------------

def save_analysis(
    user_id: int,
    job: Dict[str, Any],
    report: Dict[str, Any],
    verification_details: Dict[str, Any],
) -> Tuple[int, int]:
    """Save job, detection result and verification details."""

    ml = report.get("ml") or {}
    company = report.get("company") or {}
    indicators = report.get("indicators") or []
    reasons = report.get("reasons") or []

    with get_conn() as conn:

        cursor = conn.execute(
            """
            INSERT INTO jobs (
                user_id,
                company_name,
                job_title,
                job_description,
                salary,
                experience,
                location,
                employment_type,
                website,
                company_email
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                job.get("company_name", ""),
                job.get("job_title", ""),
                job.get(
                    "job_description",
                    job.get("description", ""),
                ),
                job.get("salary", ""),
                job.get("experience", ""),
                job.get("location", ""),
                job.get("employment_type", ""),
                job.get("website", ""),
                job.get("company_email", ""),
            ),
        )

        job_id = cursor.lastrowid

        cursor = conn.execute(
            """
            INSERT INTO detection_results (
                job_id,
                ml_prediction,
                ml_confidence,
                company_status,
                fraud_indicators,
                risk_score,
                final_classification,
                explanation,
                details_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                ml.get(
                    "label",
                    ml.get("prediction", "Unavailable"),
                ),
                ml.get("confidence"),
                company.get("status", "Not verified"),
                json.dumps(indicators, default=str),
                report.get("risk_score", 0),
                report.get("classification", "Suspicious"),
                "\n".join(
                    str(reason) for reason in reasons
                ),
                json.dumps(report, default=str),
            ),
        )

        result_id = cursor.lastrowid

        conn.execute(
            """
            INSERT INTO verification_logs (
                job_id,
                verification_details
            )
            VALUES (?, ?)
            """,
            (
                job_id,
                json.dumps(
                    verification_details,
                    default=str,
                ),
            ),
        )

    return job_id, result_id


def list_history(user_id: int):
    """Return analysis history belonging to one user."""

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                dr.id AS result_id,
                dr.created_at,
                j.company_name,
                j.job_title,
                dr.ml_prediction,
                dr.risk_score,
                dr.final_classification,
                dr.company_status
            FROM detection_results dr
            JOIN jobs j ON j.id = dr.job_id
            WHERE j.user_id = ?
            ORDER BY dr.created_at DESC
            """,
            (user_id,),
        ).fetchall()

        return [dict(row) for row in rows]


def get_detection(
    result_id: int,
    user_id: Optional[int] = None,
):
    """Get a saved report, optionally checking user ownership."""

    query = """
        SELECT dr.details_json
        FROM detection_results dr
        JOIN jobs j ON j.id = dr.job_id
        WHERE dr.id = ?
    """

    params = [result_id]

    if user_id is not None:
        query += " AND j.user_id = ?"
        params.append(user_id)

    with get_conn() as conn:
        row = conn.execute(
            query,
            params,
        ).fetchone()

        if not row:
            return None

        try:
            report = json.loads(
                row["details_json"] or "{}"
            )

            return (
                report
                if isinstance(report, dict)
                else None
            )

        except (TypeError, ValueError):
            return None


# ----------------------------------------------------------------
# REPORT SUBMISSION
# ----------------------------------------------------------------

def reportable_jobs(user_id: int):
    """Return user's analysed jobs not yet reported by them."""

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                j.id AS job_id,
                j.company_name,
                j.job_title,
                dr.final_classification,
                dr.risk_score
            FROM jobs j
            JOIN detection_results dr ON dr.job_id = j.id
            LEFT JOIN reports r
                ON r.job_id = j.id
                AND r.user_id = ?
            WHERE j.user_id = ?
                AND r.id IS NULL
            ORDER BY j.created_at DESC
            """,
            (user_id, user_id),
        ).fetchall()

        return [dict(row) for row in rows]


def create_report(
    job_id: int,
    user_id: int,
    reason: str,
):
    """Submit a report only for a job owned by the current user."""

    if not reason or not reason.strip():
        return False, "Please enter a report reason."

    with get_conn() as conn:

        job = conn.execute(
            """
            SELECT id
            FROM jobs
            WHERE id = ? AND user_id = ?
            """,
            (job_id, user_id),
        ).fetchone()

        if not job:
            return False, "Job record not found."

        try:
            conn.execute(
                """
                INSERT INTO reports (
                    job_id,
                    user_id,
                    report_reason
                )
                VALUES (?, ?, ?)
                """,
                (job_id, user_id, reason.strip()),
            )

            return True, "Report submitted successfully."

        except sqlite3.IntegrityError:
            return False, "You have already reported this job."


def find_user_job(
    user_id: int,
    company: str,
    title: str,
    website: str,
):
    """Find an existing job belonging to the user."""

    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id
            FROM jobs
            WHERE user_id = ?
                AND LOWER(company_name) = LOWER(?)
                AND LOWER(job_title) = LOWER(?)
                AND website = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id, company, title, website),
        ).fetchone()

        return row["id"] if row else None


def create_job_stub(
    user_id: int,
    company: str,
    title: str,
    description: str,
    website: str,
    email: str,
):
    """Create a minimal job record for manual reporting."""

    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO jobs (
                user_id,
                company_name,
                job_title,
                job_description,
                website,
                company_email
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                company,
                title,
                description,
                website,
                email,
            ),
        )

        return cursor.lastrowid


def user_reports(user_id: int):
    """List reports submitted by a particular user."""

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                r.id,
                j.company_name,
                j.job_title,
                r.report_reason,
                r.status,
                r.created_at
            FROM reports r
            JOIN jobs j ON j.id = r.job_id
            WHERE r.user_id = ?
            ORDER BY r.created_at DESC
            """,
            (user_id,),
        ).fetchall()

        return [dict(row) for row in rows]


# ----------------------------------------------------------------
# ADMIN DASHBOARD
# ----------------------------------------------------------------

def get_stats():
    """Return dashboard summary statistics."""

    with get_conn() as conn:

        users = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        analyzed = conn.execute(
            "SELECT COUNT(*) FROM detection_results"
        ).fetchone()[0]

        reports = conn.execute(
            "SELECT COUNT(*) FROM reports"
        ).fetchone()[0]

        pending = conn.execute(
            """
            SELECT COUNT(*)
            FROM reports
            WHERE status = 'Pending'
            """
        ).fetchone()[0]

        counts = conn.execute(
            """
            SELECT
                SUM(
                    CASE
                        WHEN final_classification = 'Fake'
                        THEN 1 ELSE 0
                    END
                ) AS fake,

                SUM(
                    CASE
                        WHEN final_classification = 'Suspicious'
                        THEN 1 ELSE 0
                    END
                ) AS suspicious,

                SUM(
                    CASE
                        WHEN final_classification = 'Genuine'
                        THEN 1 ELSE 0
                    END
                ) AS genuine

            FROM detection_results
            """
        ).fetchone()

        return {
            "users": users,
            "analyzed": analyzed,
            "reports": reports,
            "pending_reports": pending,
            "fake": counts["fake"] or 0,
            "suspicious": counts["suspicious"] or 0,
            "genuine": counts["genuine"] or 0,
        }


def risk_scores():
    """Return all saved risk scores."""

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT risk_score
            FROM detection_results
            """
        ).fetchall()

        return [row["risk_score"] for row in rows]


def daily_counts():
    """Return daily classification totals."""

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                DATE(created_at) AS day,
                final_classification AS classification,
                COUNT(*) AS n
            FROM detection_results
            GROUP BY DATE(created_at), final_classification
            ORDER BY day
            """
        ).fetchall()

        return [dict(row) for row in rows]


def recent_detections(limit: int = 15):
    """Return recent analysis activity."""

    try:
        limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        limit = 15

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                dr.id AS result_id,
                dr.created_at,
                u.name AS user_name,
                j.company_name,
                j.job_title,
                dr.final_classification,
                dr.risk_score
            FROM detection_results dr
            JOIN jobs j ON j.id = dr.job_id
            JOIN users u ON u.id = j.user_id
            ORDER BY dr.created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        return [dict(row) for row in rows]


def list_reports(status: str = "All"):
    """List reports for administrator review."""

    query = """
        SELECT
            r.id,
            r.created_at,
            r.status,
            j.company_name,
            j.job_title,
            u.name AS reporter,
            u.email AS reporter_email,
            r.report_reason,
            r.admin_note,
            j.website,
            j.company_email,
            dr.id AS result_id,
            dr.final_classification,
            dr.risk_score
        FROM reports r
        JOIN jobs j ON j.id = r.job_id
        JOIN users u ON u.id = r.user_id
        LEFT JOIN detection_results dr ON dr.job_id = j.id
    """

    params = []

    if status != "All":
        query += " WHERE r.status = ?"
        params.append(status)

    query += " ORDER BY r.created_at DESC"

    with get_conn() as conn:
        rows = conn.execute(
            query,
            params,
        ).fetchall()

        return [dict(row) for row in rows]


def update_report(
    report_id: int,
    status: str,
    note: str,
) -> bool:
    """Update report status and administrator note."""

    if status not in config.REPORT_STATUSES:
        return False

    with get_conn() as conn:
        cursor = conn.execute(
            """
            UPDATE reports
            SET
                status = ?,
                admin_note = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, note.strip(), report_id),
        )

        return cursor.rowcount > 0
