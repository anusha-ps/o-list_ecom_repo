from fastapi.testclient import TestClient
from member4_application.api import app
client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "healthy"

def test_application():
    r = client.get("/api/application")
    assert r.status_code == 200 and "name" in r.json()

def test_pipeline_status():
    assert client.get("/api/pipeline/status").status_code == 200

def test_invalid_limit():
    assert client.get("/api/pipeline/runs?limit=1000").status_code == 400
