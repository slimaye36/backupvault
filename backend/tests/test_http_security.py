from fastapi.testclient import TestClient

from app.main import app


def test_health_has_security_headers():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=()"


def test_protected_file_endpoint_requires_authentication():
    client = TestClient(app)
    response = client.get("/api/files")
    assert response.status_code == 401


def test_admin_endpoint_requires_authentication():
    client = TestClient(app)
    response = client.get("/api/admin/users")
    assert response.status_code == 401
