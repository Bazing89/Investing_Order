from fastapi.testclient import TestClient

from app.core.config import get_settings


def test_service_and_database_health(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == get_settings().app_name

    response = client.get("/api/health/db")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "postgresql"
    assert body["pgvector"] is not None


# browser preflight from the frontend should be allowed
# uses the configured origin, so a custom CORS_ORIGINS in .env doesn't break it
def test_cors_allows_frontend_origin(client) -> None:
    origin = get_settings().cors_origins[0]
    response = client.options(
        "/api/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
