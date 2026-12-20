"""SQLite schema and constants."""

ROLES = ("user", "admin")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user','admin')),
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS jobs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_name    TEXT NOT NULL,
    job_title       TEXT NOT NULL,
    job_description TEXT NOT NULL,
    salary          TEXT,
    experience      TEXT,
    location        TEXT,
    employment_type TEXT,
    website         TEXT,
    company_email   TEXT,
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS detection_results (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id               INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    ml_prediction        TEXT,
    ml_confidence        REAL,
    company_status       TEXT,
    fraud_indicators     TEXT,
    risk_score           REAL NOT NULL,
    final_classification TEXT NOT NULL CHECK (final_classification IN ('Genuine','Fake','Suspicious')),
    explanation          TEXT,
    details_json         TEXT,
    created_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id        INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    report_reason TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'Pending',
    admin_note    TEXT,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TEXT,
    UNIQUE (job_id, user_id)
);

CREATE TABLE IF NOT EXISTS verification_logs (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id               INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    verification_details TEXT,
    created_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_jobs_user      ON jobs(user_id);
CREATE INDEX IF NOT EXISTS idx_results_job    ON detection_results(job_id);
CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status);
CREATE INDEX IF NOT EXISTS idx_vlogs_job      ON verification_logs(job_id);
"""
