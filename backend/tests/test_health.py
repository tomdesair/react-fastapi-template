from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError


def test_alive_reports_healthy_service(client: TestClient) -> None:
    response = client.get("/api/v1/health/alive")
    paths = client.get("/api/openapi.json").json()["paths"]

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
    # Probe routes must remain discoverable through OpenAPI because
    # operators and consumers rely on the same documented contract.
    assert "/api/v1/health/alive" in paths
    assert "/api/v1/health/ready" in paths


def test_ready_checks_database_query(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ready_reports_database_failure(client: TestClient) -> None:
    def fail_to_open_session() -> None:
        # Raising at session creation models an unavailable database and
        # ensures readiness reports 503 before SQL can execute.
        raise OperationalError("SELECT 1", {}, Exception("database unavailable"))

    # Replacing only the request-visible adapter isolates this failure
    # without changing the lifespan or application router.
    client.app.state.database = SimpleNamespace(sessions=fail_to_open_session)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database is unavailable"}
