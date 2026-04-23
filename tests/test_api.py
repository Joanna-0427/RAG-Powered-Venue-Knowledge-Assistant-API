from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["service"] == "venue-knowledge-assistant"


def test_openapi():
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert "TeloHive" in r.json()["info"]["title"]
