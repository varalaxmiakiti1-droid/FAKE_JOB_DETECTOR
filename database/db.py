
def save_analysis(
    user_id: int,
    job: Dict[str, Any],
    report: Dict[str, Any],
    verification_details: Dict[str, Any]
) -> Tuple[int, int]:
    """Save job, detection result and verification details."""

    import json

    ml = report.get("ml", {})
    company = report.get("company", {})
    indicators = report.get("indicators", [])
    reasons = report.get("reasons", [])

    with get_conn() as conn:

        cur = conn.execute(
            """INSERT INTO jobs (
                user_id, company_name, job_title, job_description,
                salary, experience, location, employment_type,
                website, company_email
            ) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                user_id,
                job.get("company_name", ""),
                job.get("job_title", ""),
                job.get("job_description", ""),
                job.get("salary", ""),
                job.get("experience", ""),
                job.get("location", ""),
                job.get("employment_type", ""),
                job.get("website", ""),
                job.get("company_email", "")
            )
        )

        job_id = cur.lastrowid

        cur = conn.execute(
            """INSERT INTO detection_results (
                job_id, ml_prediction, ml_confidence, company_status,
                fraud_indicators, risk_score, final_classification,
                explanation, details_json
            ) VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                job_id,
                ml.get("label", "Unavailable"),
                ml.get("confidence"),
                company.get("status", "Not verified"),
                json.dumps(indicators),
                report.get("risk_score", 0),
                report.get("classification", "Suspicious"),
                "\n".join(reasons),
                json.dumps(report)
            )
        )

        result_id = cur.lastrowid

        conn.execute(
            """INSERT INTO verification_logs
               (job_id, verification_details)
               VALUES (?,?)""",
            (job_id, json.dumps(verification_details))
        )

    return job_id, result_id
