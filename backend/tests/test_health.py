from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app, get_engine, get_redis_client


class FakeConnection:
    def __init__(self, fail: bool) -> None:
        self._fail = fail

    async def __aenter__(self):
        if self._fail:
            raise ConnectionError("database unreachable")
        return self

    async def __aexit__(self, *exc_info) -> bool:
        return False

    async def execute(self, statement) -> None:  # type: ignore[no-untyped-def]
        return None


class FakeEngine:
    def __init__(self, fail: bool = False) -> None:
        self._fail = fail

    def connect(self) -> FakeConnection:
        return FakeConnection(self._fail)


class FakeRedis:
    def __init__(self, fail: bool = False) -> None:
        self._fail = fail

    async def ping(self) -> None:
        if self._fail:
            raise ConnectionError("redis unreachable")


def make_client(database_fails: bool = False, redis_fails: bool = False) -> TestClient:
    app = create_app(
        Settings(
            _env_file=None,
            database_url="postgresql+asyncpg://user:pass@localhost:5432/db",
            redis_url="redis://localhost:6379/0",
        )
    )
    app.dependency_overrides[get_engine] = lambda: FakeEngine(fail=database_fails)
    app.dependency_overrides[get_redis_client] = lambda: FakeRedis(fail=redis_fails)
    return TestClient(app)


def test_health_is_alive() -> None:
    response = make_client().get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_reports_database_and_redis() -> None:
    response = make_client().get("/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


def test_ready_fails_with_error_shape_when_database_is_down() -> None:
    response = make_client(database_fails=True).get("/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "NOT_READY"
    assert "database" in body["message"]
    assert "redis" not in body["message"]


def test_ready_fails_with_error_shape_when_redis_is_down() -> None:
    response = make_client(redis_fails=True).get("/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "NOT_READY"
    assert "redis" in response.json()["message"]


def test_cors_allows_only_the_frontend_origin() -> None:
    client = make_client()
    preflight = {"Access-Control-Request-Method": "POST"}

    allowed = client.options(
        "/api/v1/analysis/run",
        headers={"Origin": "http://localhost:3000", **preflight},
    )
    blocked = client.options(
        "/api/v1/analysis/run",
        headers={"Origin": "http://evil.test", **preflight},
    )

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in blocked.headers
