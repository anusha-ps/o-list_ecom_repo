import os, platform, requests
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from shared.database import get_runs
from shared.paths import FEATURES, PROCESSED, MODELS

app = FastAPI(title=os.getenv("APP_NAME", "Retail Order Intelligence"),
              version=os.getenv("APP_VERSION", "1.0.0"))

@app.get("/health")
def health():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}

@app.get("/api/application")
def application():
    return {"name": app.title, "version": app.version, "framework": "FastAPI",
            "python_version": platform.python_version(),
            "deployment": os.getenv("DEPLOYMENT_ENV", "OCI Compute / Docker"),
            "docs": "/docs"}

@app.get("/api/pipeline/status")
def pipeline_status():
    return {"processed_data": FEATURES.exists(),
            "eda_summary": (PROCESSED / "eda_summary.json").exists(),
            "model": (MODELS / "late_delivery_model.joblib").exists(),
            "model_metrics": (PROCESSED / "model_metrics.json").exists()}

@app.get("/api/pipeline/runs")
def pipeline_runs(limit: int = 20):
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 100")
    return {"runs": get_runs(limit)}

@app.get("/api/analytics/summary")
def analytics_summary():
    p = PROCESSED / "eda_summary.json"
    if not p.exists(): raise HTTPException(404, "Run pipeline first")
    import json
    return json.loads(p.read_text())

@app.get("/api/model/metrics")
def model_metrics():
    p = PROCESSED / "model_metrics.json"
    if not p.exists(): raise HTTPException(404, "Run model training first")
    import json
    return json.loads(p.read_text())

@app.get("/api/oci/instance")
def oci_instance():
    # OCI metadata service is accessible only from inside an OCI Compute instance.
    # Return selected non-secret metadata only.
    try:
        r = requests.get("http://169.254.169.254/opc/v2/instance/",
                         headers={"Authorization": "Bearer Oracle"}, timeout=2)
        r.raise_for_status()
        m = r.json()
        return {k: m.get(k) for k in
                ["availabilityDomain", "region", "id", "displayName", "shape", "lifecycleState"]}
    except requests.RequestException:
        raise HTTPException(503, "OCI instance metadata is unavailable (expected when running locally)")
