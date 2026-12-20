"""Home page: introduction, features, how it works."""
import streamlit as st

import config
from auth.authentication import current_user
from ml.predict import is_model_available
from utils.helpers import go


def render() -> None:
    st.title("🛡️ " + config.APP_NAME)
    st.markdown("##### Screen job offers for scam warning signs before you share money or personal details.")

    if not is_model_available():
        st.info("ML model not trained yet. The app still works using company checks and fraud-indicator rules; "
                "see the README to train the model with the EMSCAD dataset.")

    user = current_user()
    c1, c2, _ = st.columns([1, 1, 3])
    if user:
        if c1.button("🔍 Analyze a job", type="primary"):
            go("analysis")
    else:
        if c1.button("Log in", type="primary"):
            go("login")
        if c2.button("Create account"):
            go("register")

    st.divider()
    st.subheader("What it checks")
    a, b, c = st.columns(3)
    with a:
        st.markdown("**🤖 ML text analysis**\n\nA TF-IDF classifier trained on a public fake-job dataset scores the posting text.")
        st.markdown("**🏢 Company signals**\n\nWebsite format and reachability, email-vs-website domain match, free-mail use.")
    with b:
        st.markdown("**🚩 Fraud indicators**\n\nFees, sensitive-data requests, unrealistic pay, urgency, messaging-app contact, vague details.")
        st.markdown("**📊 Transparent risk score**\n\nA 0–100 score with a visible breakdown of every factor.")
    with c:
        st.markdown("**📝 History & reports**\n\nEvery analysis is saved. Report suspicious jobs for admin review.")
        st.markdown("**🔒 Privacy-minded**\n\nPasswords are hashed; no personal data is sent to an LLM; URLs are fetched with SSRF protection.")

    st.divider()
    st.subheader("How it works")
    st.markdown(
        "1. **Extract** – your form is normalised and key features are pulled out.\n"
        "2. **Analyse in parallel** – the ML model and the company-verification agent run at the same time.\n"
        "3. **Detect fraud indicators** – a rule engine flags warning signs with severity levels.\n"
        "4. **Assess risk** – results are combined into a 0–100 score: "
        f"Low (0–{config.RISK_MEDIUM_MIN - 1}), Medium ({config.RISK_MEDIUM_MIN}–{config.RISK_HIGH_MIN - 1}), "
        f"High ({config.RISK_HIGH_MIN}–100).\n"
        "5. **Decide & explain** – the job is labelled *Genuine*, *Suspicious* or *Fake*, with reasons and safety advice."
    )
    st.warning("⚠️ Results are an **estimated screening score, not proof** of fraud or of legitimacy. "
               "A reachable website does not verify a company, and 'Genuine' only means no strong red flags were found.")
