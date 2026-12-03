import json
import os
import platform
from collections import deque
from datetime import datetime, timezone

import requests
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query

from shared.database import get_run, get_runs, get_stats
from shared.paths import EDA_SUMMARY, FEATURES, LOGS, MODEL_FILE, MODEL_METRICS, NORMALIZED, PREPROCESSING_REPORT
from member3_cloud_dataops.pipeline import FLOW, run as run_pipeline

app = FastAPI(title=os.getenv("APP_NAME", "Retail Order Intelligence"),
              version=os.getenv("APP_VERSION", "1.0.0"),
              description="Olist late-delivery pipeline: monitoring, analytics and deployment details.")
STARTED = datetime.now(timezone.utc)


def read_json(path, missing_msg):
    if not path.exists():
        raise HTTPException(404, missing_msg)
    return json.loads(path.read_text())


@app.get("/health", tags=["application"])
def health():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/api/application", tags=["application"])
def application():
    return {"name": app.title, "version": app.version, "framework": "FastAPI",
            "python_version": platform.python_version(), "host": platform.node(),
            "deployment": os.getenv("DEPLOYMENT_ENV", "local"),
            "started_at": STARTED.isoformat(),
            "uptime_seconds": round((datetime.now(timezone.utc) - STARTED).total_seconds()),
            "schedule": "*/2 * * * * (cron)", "docs": "/docs"}


@app.get("/api/pipeline/flow", tags=["pipeline"])
def pipeline_flow():
    return {"steps": FLOW, "schedule": "every 2 minutes"}


@app.get("/api/pipeline/status", tags=["pipeline"])
def pipeline_status():
    runs = get_runs(1)
    return {"last_run": runs[0] if runs else None,
            "artefacts": {"processed_data": FEATURES.exists(),
                          "normalized_data": NORMALIZED.exists(),
                          "preprocessing_report": PREPROCESSING_REPORT.exists(),
                          "eda_summary": EDA_SUMMARY.exists(),
                          "model": MODEL_FILE.exists(),
                          "model_metrics": MODEL_METRICS.exists()}}


@app.get("/api/pipeline/stats", tags=["pipeline"])
def pipeline_stats():
    return get_stats()


@app.get("/api/pipeline/runs", tags=["pipeline"])
def pipeline_runs(limit: int = 20):
    if limit < 1 or limit > 100:
        raise HTTPException(400, "limit must be between 1 and 100")
    return {"runs": get_runs(limit)}


@app.get("/api/pipeline/runs/{run_id}", tags=["pipeline"])
def pipeline_run(run_id: int):
    run = get_run(run_id)
    if run is None:
        raise HTTPException(404, f"Run {run_id} not found")
    return run


@app.post("/api/pipeline/trigger", status_code=202, tags=["pipeline"])
def pipeline_trigger(background: BackgroundTasks, force: bool = False):
    background.add_task(run_pipeline, force, "api")
    return {"accepted": True, "force": force, "check": "/api/pipeline/runs?limit=1"}


@app.get("/api/pipeline/logs", tags=["pipeline"])
def pipeline_logs(lines: int = Query(50, ge=1, le=500)):
    log = LOGS / "pipeline.log"
    if not log.exists():
        raise HTTPException(404, "No pipeline log yet")
    with log.open() as f:
        return {"lines": [line.rstrip() for line in deque(f, maxlen=lines)]}


@app.get("/api/data/preprocessing", tags=["analytics"])
def preprocessing_report():
    return read_json(PREPROCESSING_REPORT, "Run pipeline first")


@app.get("/api/analytics/summary", tags=["analytics"])
def analytics_summary():
    return read_json(EDA_SUMMARY, "Run pipeline first")


@app.get("/api/model/metrics", tags=["analytics"])
def model_metrics():
    return read_json(MODEL_METRICS, "Run model training first")


IMDS = "http://169.254.169.254"


def aws_instance():
    token = requests.put(f"{IMDS}/latest/api/token", headers={"X-aws-ec2-metadata-token-ttl-seconds": "60"},
                         timeout=1).text
    h = {"X-aws-ec2-metadata-token": token}
    doc = requests.get(f"{IMDS}/latest/dynamic/instance-identity/document", headers=h, timeout=1)
    doc.raise_for_status()
    d = doc.json()
    return {"provider": "AWS EC2", "instance_id": d["instanceId"], "instance_type": d["instanceType"],
            "region": d["region"], "availability_zone": d["availabilityZone"], "image_id": d["imageId"],
            "launched_at": d["pendingTime"],
            "hostname": requests.get(f"{IMDS}/latest/meta-data/local-hostname", headers=h, timeout=1).text}


def oci_instance():
    r = requests.get(f"{IMDS}/opc/v2/instance/", headers={"Authorization": "Bearer Oracle"}, timeout=1)
    r.raise_for_status()
    m = r.json()
    return {"provider": "OCI Compute", "instance_id": m.get("id"), "instance_type": m.get("shape"),
            "region": m.get("region"), "availability_zone": m.get("availabilityDomain"),
            "image_id": m.get("image"), "launched_at": m.get("timeCreated"), "hostname": m.get("displayName")}


@app.get("/api/cloud/instance", tags=["deployment"])
def cloud_instance():
    for probe in (aws_instance, oci_instance):
        try:
            return probe()
        except (requests.RequestException, KeyError, ValueError):
            continue
    raise HTTPException(503, "Cloud instance metadata is unavailable (expected when running locally)")
