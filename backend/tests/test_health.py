"""Integration test for the /api/health endpoint."""

from httpx import ASGITransport, AsyncClient

from app.main import app


async def test_health_endpoint() -> None:
    """Verify PostgreSQL, pgvector, and Redis all report ok."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "postgres": "ok",
        "pgvector": "ok",
        "redis": "ok",
    }
