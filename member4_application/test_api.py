from fastapi.testclient import TestClient
from member4_application.api import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "healthy"


def test_application():
    r = client.get("/api/application")
    assert r.status_code == 200
    assert {"name", "version", "deployment", "uptime_seconds"} <= r.json().keys()


def test_pipeline_flow():
    r = client.get("/api/pipeline/flow")
    assert r.status_code == 200
    assert [s["step"] for s in r.json()["steps"]] == ["ingestion", "preprocessing", "eda", "training"]


def test_pipeline_status():
    r = client.get("/api/pipeline/status")
    assert r.status_code == 200 and "artefacts" in r.json()


def test_pipeline_stats():
    r = client.get("/api/pipeline/stats")
    assert r.status_code == 200 and "total" in r.json()


def test_runs_limit_validation():
    assert client.get("/api/pipeline/runs?limit=5").status_code == 200
    assert client.get("/api/pipeline/runs?limit=1000").status_code == 400
    assert client.get("/api/pipeline/runs?limit=0").status_code == 400


def test_unknown_run_returns_404():
    assert client.get("/api/pipeline/runs/999999999").status_code == 404


def test_bad_run_id_returns_422():
    assert client.get("/api/pipeline/runs/abc").status_code == 422


def test_logs_line_validation():
    assert client.get("/api/pipeline/logs?lines=0").status_code == 422


def test_oci_metadata_unavailable_locally():
    assert client.get("/api/oci/instance").status_code in (200, 503)


def test_unknown_route_returns_404():
    assert client.get("/api/does-not-exist").status_code == 404
