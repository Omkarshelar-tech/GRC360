from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health() -> None:
    """Smoke test to verify that GET /health responds with 200 and healthy status."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
