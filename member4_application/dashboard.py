import os
import pandas as pd
import requests
import streamlit as st
from shared.paths import PROCESSED

st.set_page_config(page_title="Retail Intelligence", layout="wide")
st.title("Retail Order Intelligence & Delivery Risk Analytics")
st.caption("Olist dataset | Late-delivery prediction | DataOps monitoring")
api = st.sidebar.text_input("API base URL", os.getenv("API_URL", "http://localhost:8000"))
public_api = os.getenv("PUBLIC_API_URL", api)
if st.sidebar.button("Refresh"):
    st.rerun()


def fetch(path):
    try:
        r = requests.get(api + path, timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        st.warning(f"{path}: {e}")
        return None


CHARTS = [("delivery_target_distribution.png", "Target distribution"),
          ("numeric_histograms.png", "Numeric distributions"),
          ("late_delivery_by_state.png", "Late rate by customer state"),
          ("late_delivery_by_category.png", "Late rate by product category"),
          ("delivery_days_boxplot.png", "Estimated delivery days vs late"),
          ("late_rate_by_delivery_bin.png", "Binned delivery window"),
          ("review_score_vs_late.png", "Review score vs late delivery"),
          ("correlation_heatmap.png", "Correlation heatmap"),
          ("feature_importance_mi.png", "Feature importance (mutual information)")]

tab_a, tab_b, tab_c = st.tabs(["Retail analytics", "Pipeline monitoring", "Application & APIs"])

with tab_a:
    s = fetch("/api/analytics/summary")
    if s:
        x, y, z = st.columns(3)
        x.metric("Orders analysed", f"{s['rows']:,}")
        y.metric("Features", s["columns"])
        z.metric("Late delivery rate", f"{s['late_delivery_rate']:.1%}")
        cols = st.columns(2)
        for i, (name, title) in enumerate(CHARTS):
            img = PROCESSED / name
            if img.exists():
                with cols[i % 2]:
                    st.subheader(title)
                    st.image(str(img), width="stretch")
        l, r = st.columns(2)
        l.subheader("Missing values (before imputation)"); l.json(s["missing_values"])
        r.subheader("Cramér's V with target"); r.json(s["cramers_v_with_target"])
    else:
        st.info("Run the pipeline to generate analytics.")

with tab_b:
    stats = fetch("/api/pipeline/stats")
    if stats:
        a, b, c, d = st.columns(4)
        a.metric("Total runs", stats["total"] or 0)
        b.metric("Successful", stats["success"] or 0)
        c.metric("Failed", stats["failed"] or 0)
        d.metric("Avg duration (s)", f"{stats['avg_duration'] or 0:.2f}")
        st.caption(f"Last run: {stats['last_run']}")
    result = fetch("/api/pipeline/runs?limit=30")
    if result and result["runs"]:
        runs = pd.DataFrame(result["runs"])
        st.subheader("Recent executions")
        st.dataframe(runs, width="stretch", hide_index=True)
        st.bar_chart(runs.set_index("id")["duration"])
        latest = fetch(f"/api/pipeline/runs/{runs.id.iloc[0]}")
        if latest:
            st.subheader(f"Steps of run {latest['id']}")
            st.dataframe(pd.DataFrame(latest["steps"]), width="stretch", hide_index=True)
    logs = fetch("/api/pipeline/logs?lines=40")
    if logs:
        st.subheader("Pipeline log (tail)")
        st.code("\n".join(logs["lines"]), language="log")

with tab_c:
    l, r = st.columns(2)
    l.subheader("Application details"); l.json(fetch("/api/application") or {})
    r.subheader("Pipeline flow"); r.json(fetch("/api/pipeline/flow") or {})
    l.subheader("Deployment (cloud instance metadata)"); l.json(fetch("/api/cloud/instance") or {})
    r.subheader("Model metrics"); r.json(fetch("/api/model/metrics") or {})
    st.markdown(f"[Open API Swagger documentation]({public_api}/docs)")
