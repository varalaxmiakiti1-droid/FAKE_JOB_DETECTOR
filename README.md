# 🛡️ Fake Job Offer Detector

Streamlit + LangGraph multi-agent screening tool for job offers. It combines a TF-IDF ML model, a company-verification
agent and a fraud-indicator rule engine into a transparent 0–100 risk score and a Genuine / Suspicious / Fake label.

> **The result is an estimated screening score, not proof of fraud or legitimacy.** A reachable website does not verify a company.

## Setup (Python 3.10+)

```bash
cd fake_job_detector
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env   then edit .env
```

Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` – that account is created as Admin on first start
(password: 8+ chars, letters and digits). Public registration only ever creates normal users.

## Train the ML model (needed for ML predictions)

1. Download the public **EMSCAD "Real / Fake Job Posting Prediction"** CSV (`fake_job_postings.csv`, e.g. from Kaggle –
   check its licence terms yourself) and put it in `data/`.
   Any CSV with a `description` column and a 0/1 `fraudulent` column works (`title`, `company_profile`, `requirements`,
   `benefits` are used if present).
2. Run:
   ```bash
   python -m ml.train_model                       # uses data/fake_job_postings.csv
   python -m ml.train_model --data path/to/file.csv
   ```
It removes duplicate postings, splits first, fits TF-IDF on training data only, compares Logistic Regression and Random Forest
(accuracy / precision / recall / F1), picks the winner by **cross-validation on the training split**, and saves
`models/job_model.joblib` + `models/metrics.json`.

**Without a trained model the app still runs**: the ML step is reported as "Unavailable" and the score is computed from
company checks and fraud indicators only (re-scaled to 0–100, and the breakdown says so). Nothing is ever faked.
Reported metrics are on the dataset's held-out split – not real-world accuracy. Model scores are uncalibrated.
Only load `.joblib` files you trained yourself (pickle format).

## Run

```bash
streamlit run app.py
```

## Architecture

```
START → extract → ┬ ml_prediction ────────┬→ fraud_detection → risk_assessment → final_decision → save_results → END
                  └ company_verification ─┘        (parallel)
```
* `agents/graph.py` – `StateGraph` with typed state (`agents/state.py`), parallel fan-out/join, conditional routing
  (invalid input → END; nothing saved without a result). Every node is wrapped by `safe_node`, so one failing step
  degrades the result instead of crashing the run.
* `agents/company_agent.py` – itself a small LangGraph sub-graph (validate → probe website → analyse).
* Scoring rules: `utils/risk_calculator.py`; every weight/threshold: `config.py` (or `.env`).
  `score = 35·ML fraud score + 25·company risk + min(severity points, 40)`; bands 0–29 Low, 30–59 Medium, 60–100 High.
  *Fake* requires a high score **plus** corroboration (ML says fake, a Critical indicator, or ≥2 High indicators).
* Optional LLM (`LLM_ENABLED=true`, OpenAI-compatible API): only rewrites the structured result as prose. The job text,
  emails and phone numbers are never sent, and the LLM cannot change the classification.

## Security notes
PBKDF2-HMAC-SHA256 password hashing (390k iterations, per-user salt) · login lock-out after repeated failures ·
parameterised SQL everywhere · admin pages re-check role in the DB · website checks block private/loopback/link-local
addresses, non-80/443 ports, re-validate every redirect, use timeouts and a 500 KB cap, and treat pages as inert text ·
API keys only from environment · all user text rendered via Streamlit widgets (no raw HTML from user input).
Limitation: DNS is checked before each request but not pinned, so a determined DNS-rebinding attacker is not fully excluded –
run behind an egress firewall in production. Sessions live in Streamlit session state (no persistent login across browser refresh).

## Layout
`app.py` entry · `config.py` · `agents/` · `auth/` · `database/` · `ml/` · `pages/` (render functions wired with
`st.navigation`, which replaces Streamlit's automatic `pages/` discovery) · `utils/` · `data/` · `models/`
