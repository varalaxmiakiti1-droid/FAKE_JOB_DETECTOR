
"""Database models and SQLite schema for Fake Job Detector."""

ROLES = ("user", "admin")

REPORT_STATUSES = (
    "Pending",
    "Reviewed",
    "Resolved",
    "Rejected",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user'
        CHECK(role IN ('user', 'admin')),
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    company_name TEXT NOT NULL,
    job_title TEXT NOT NULL,
    job_description TEXT NOT NULL,
    salary TEXT DEFAULT '',
    experience TEXT DEFAULT '',
    location TEXT DEFAULT '',
    employment_type TEXT DEFAULT '',
    website TEXT DEFAULT '',
    company_email TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS detection_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    ml_prediction TEXT,
    ml_confidence REAL,
    company_status TEXT,
    fraud_indicators TEXT,
    risk_score REAL DEFAULT 0,
    final_classification TEXT,
    explanation TEXT,
    details_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (job_id) REFERENCES jobs(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS verification_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    verification_details TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (job_id) REFERENCES jobs(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    report_reason TEXT NOT NULL,
    status TEXT DEFAULT 'Pending'
        CHECK(
            status IN (
                'Pending',
                'Reviewed',
                'Resolved',
                'Rejected'
            )
        ),
    admin_note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (job_id) REFERENCES jobs(id)
        ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,
    UNIQUE(job_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_jobs_user_id
ON jobs(user_id);

CREATE INDEX IF NOT EXISTS idx_results_job_id
ON detection_results(job_id);

CREATE INDEX IF NOT EXISTS idx_reports_user_id
ON reports(user_id);

CREATE INDEX IF NOT EXISTS idx_reports_status
ON reports(status);
"""
