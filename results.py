"""Detection results page + reusable report renderer (also used by History)."""
import pandas as pd
import plotly.graph_objects as go_
import streamlit as st

import config
from auth.authentication import require_login
from utils.helpers import SEVERITY_ICON, go

_COLORS = {"Genuine": "#2e9e5b", "Suspicious": "#e0a100", "Fake": "#d63b3b"}
_STATUS_ICON = {"ok": "✅", "warn": "⚠️", "bad": "❌", "info": "ℹ️"}


def _gauge(score: float) -> go_.Figure:
    fig = go_.Figure(go_.Indicator(
        mode="gauge+number", value=score, number={"suffix": " / 100"},
        gauge={"axis": {"range": [0, 100]}, "bar": {"color": "#222"},
               "steps": [{"range": [0, config.RISK_MEDIUM_MIN], "color": "#bfe8cd"},
                         {"range": [config.RISK_MEDIUM_MIN, config.RISK_HIGH_MIN], "color": "#fbe3a1"},
                         {"range": [config.RISK_HIGH_MIN, 100], "color": "#f4b5b5"}]},
        title={"text": "Estimated risk score"}))
    fig.update_layout(height=260, margin=dict(l=20, r=20, t=50, b=10))
    return fig


def render_report(r: dict) -> None:
    cls, score, level = r["classification"], r["risk_score"], r["risk_level"]
    banner = {"Genuine": st.success, "Suspicious": st.warning, "Fake": st.error}[cls]
    banner(f"### Final result: **{cls}**  \n{r.get('classification_rule', '')}")
    job = r.get("job", {})
    st.caption(f"{job.get('job_title', '')} · {job.get('company_name', '')}")

    ml = r["ml"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Classification", cls)
    m2.metric("Risk score", f"{score:.0f} / 100", level + " risk", delta_color="off")
    m3.metric("ML prediction", ml["label"] if ml.get("available") else "Unavailable")
    m4.metric("Model confidence", f"{ml['confidence']:.0%}" if ml.get("available") else "—")
    st.progress(min(max(score / 100, 0.0), 1.0), text=f"Risk level: {level}")
    st.caption("⚠️ " + r.get("disclaimer", ""))
    if r.get("errors"):
        st.warning("Some steps had problems and were skipped: " + "; ".join(r["errors"]))

    tabs = st.tabs(["Why", "Score breakdown", "ML model", "Company check", "Fraud indicators", "What to do"])

    with tabs[0]:
        if r.get("narrative"):
            st.markdown("**AI summary** (written from the structured results only)")
            st.write(r["narrative"])
        for line in r["reasons"]:
            st.markdown(f"- {line}")

    with tabs[1]:
        g, b = st.columns([1, 1])
        g.plotly_chart(_gauge(score))
        df = pd.DataFrame(r["breakdown"])
        fig = go_.Figure()
        fig.add_bar(x=df["points"], y=df["factor"], orientation="h", name="Points", marker_color="#4b6bfb")
        fig.add_bar(x=df["max"] - df["points"], y=df["factor"], orientation="h", name="Remaining capacity",
                    marker_color="#e6e8ef")
        fig.update_layout(barmode="stack", height=260, margin=dict(l=10, r=10, t=30, b=10),
                          title="Points contributed by each factor", legend=dict(orientation="h"))
        b.plotly_chart(fig)
        st.dataframe(df.rename(columns={"factor": "Factor", "points": "Points", "max": "Max", "detail": "Detail"}),
                     hide_index=True)
        for n in r.get("breakdown_notes", []):
            st.caption(n)
        st.caption(f"Bands: Low 0–{config.RISK_MEDIUM_MIN - 1} · Medium {config.RISK_MEDIUM_MIN}–{config.RISK_HIGH_MIN - 1} "
                   f"· High {config.RISK_HIGH_MIN}–100. This is a screening estimate, not proof of fraud.")

    with tabs[2]:
        if ml.get("available"):
            c1, c2 = st.columns(2)
            c1.metric("Model confidence in its label", f"{ml['confidence']:.0%}")
            c2.metric("Raw fraud-class model score", f"{ml['fake_score']:.2f}")
            st.progress(float(ml["fake_score"]), text="Model score for 'fraudulent'")
            st.caption("**Confidence** is how sure the model is of the label it chose. The **fraud-class score** is the "
                       "model's raw output for 'fraudulent'. Neither is a calibrated probability that this job is a scam, "
                       "and the model was trained on a public dataset that may not match today's scams.")
            if ml.get("top_terms"):
                st.markdown("**Terms in this posting that pushed the score toward 'fake':** " + ", ".join(f"`{t}`" for t in ml["top_terms"]))
            st.caption(f"Model: {(ml.get('model_name') or '').replace('_', ' ')}")
        else:
            st.warning("ML model unavailable – no prediction was made. " + (ml.get("message") or ""))

    with tabs[3]:
        co = r["company"]
        st.markdown(f"**Status:** {co.get('status')}")
        st.write(co.get("summary", ""))
        for s in co.get("signals", []):
            st.markdown(f"{_STATUS_ICON.get(s['status'], '•')} **{s['signal']}** – {s['detail']}")
        st.caption("A reachable website or a matching email domain is only a signal; it does not prove the company or this job is real.")

    with tabs[4]:
        inds = r["indicators"]
        if not inds:
            st.success("No rule-based fraud indicators were triggered.")
        else:
            counts = pd.Series([i["severity"] for i in inds]).value_counts()
            cols = st.columns(4)
            for col, sev in zip(cols, ["Critical", "High", "Medium", "Low"]):
                col.metric(f"{SEVERITY_ICON[sev]} {sev}", int(counts.get(sev, 0)))
            for i in inds:
                with st.expander(f"{SEVERITY_ICON[i['severity']]} [{i['severity']}] {i['title']}"):
                    st.write(i["explanation"])
                    if i.get("evidence"):
                        st.markdown("Found: " + "; ".join(f"`{e}`" for e in i["evidence"]))
                    st.caption(f"Category: {i['category']}")

    with tabs[5]:
        for rec in r["recommendations"]:
            st.markdown(f"- {rec}")
        if r.get("job_id"):
            if st.button("🚩 Report this job", key=f"rep_{r['job_id']}"):
                st.session_state["report_job_id"] = r["job_id"]
                go("reports")


def render() -> None:
    require_login()
    st.title("📋 Detection Results")
    report = st.session_state.get("last_report")
    if not report:
        st.info("No analysis yet. Submit a job on the **Analyze Job** page.")
        if st.button("Go to Analyze Job"):
            go("analysis")
        return
    render_report(report)
