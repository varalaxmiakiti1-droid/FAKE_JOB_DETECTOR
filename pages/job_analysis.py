
    try:
        with st.spinner(
            "Running the agents: extraction → ML + company checks → fraud indicators → risk → decision..."
        ):
            state = run_analysis(user["id"], cleaned)

    except Exception:
        logger.exception("Job analysis failed")
        st.error("Something went wrong during job analysis. Please try again.")
        return

    if state.get("fatal_error") or not state.get("report"):
        st.error(state.get("fatal_error") or "The analysis could not be completed.")
        return

    st.session_state["last_report"] = state["report"]
    go("results")
