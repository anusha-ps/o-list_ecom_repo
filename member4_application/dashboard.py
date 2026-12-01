import json
import pandas as pd
import requests
import streamlit as st
from shared.paths import FEATURES, PROCESSED

st.set_page_config(page_title="Retail Intelligence", layout="wide")
st.title("Retail Order Intelligence & Delivery Risk Analytics")
st.caption("Olist dataset | Retail analytics | DataOps monitoring")
api = st.sidebar.text_input("API base URL", "http://localhost:8000")

def fetch(path):
    try:
        r = requests.get(api + path, timeout=5); r.raise_for_status()
        return r.json()
    except Exception as e:
        st.warning(f"API unavailable: {e}")
        return None

a, b, c = st.tabs(["Retail analytics", "Pipeline monitoring", "Application & APIs"])
with a:
    p = PROCESSED / "eda_summary.json"
    if p.exists():
        s = json.loads(p.read_text())
        x, y, z = st.columns(3)
        x.metric("Orders analysed", f"{s['rows']:,}")
        y.metric("Features", s["columns"])
        z.metric("Late delivery rate", f"{s['late_delivery_rate']:.1%}")
        for name, title in [("delivery_target_distribution.png", "Delivery target"),
                            ("late_delivery_by_category.png", "Late delivery by category"),
                            ("correlation_heatmap.png", "Correlation heatmap")]:
            img = PROCESSED / name
            if img.exists():
                st.subheader(title); st.image(str(img), use_container_width=True)
        st.subheader("Missing values"); st.json(s["missing_values"])
    else:
        st.info("Run the pipeline to generate analytics.")
with b:
    st.subheader("Recent scheduled executions")
    result = fetch("/api/pipeline/runs?limit=30")
    if result:
        runs = pd.DataFrame(result["runs"])
        st.dataframe(runs, use_container_width=True)
        if not runs.empty and "duration" in runs:
            st.bar_chart(runs.set_index("id")["duration"])
    st.subheader("Pipeline artefacts"); st.json(fetch("/api/pipeline/status") or {})
with c:
    st.subheader("Application details"); st.json(fetch("/api/application") or {})
    st.subheader("OCI instance metadata"); st.json(fetch("/api/oci/instance") or {})
    st.subheader("Model metrics"); st.json(fetch("/api/model/metrics") or {})
    st.markdown(f"[Open API Swagger documentation]({api}/docs)")
