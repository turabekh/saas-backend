import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.mark.skip(reason="Rate limiting disabled in test environment")
@pytest.mark.asyncio
async def test_login_rate_limit(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={
            "email": "ratelimit@example.com",
            "username": "ratelimituser",
            "password": "password123",
        },
    )

    success_count = 0
    rate_limited = False

    for i in range(15):
        response = await client.post(
            "/auth/login", json={"username": "ratelimituser", "password": "password123"}
        )

        if response.status_code == 200:
            success_count += 1
        elif response.status_code == 429:
            rate_limited = True
            break

    assert rate_limited or success_count <= 10


@pytest.mark.skip(reason="Rate limiting disabled in test environment")
@pytest.mark.asyncio
async def test_register_rate_limit(client: AsyncClient):
    rate_limited = False

    for i in range(10):
        response = await client.post(
            "/auth/register",
            json={
                "email": f"ratelimituser{i}@example.com",
                "username": f"ratelimituser{i}",
                "password": "password123",
            },
        )

        if response.status_code == 429:
            rate_limited = True
            break

    assert rate_limited


@pytest.mark.skip(reason="Rate limiting disabled in test environment")
@pytest.mark.asyncio
async def test_authenticated_endpoints_rate_limit(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "authuser@example.com", "username": "authuser", "password": "password123"},
    )

    login = await client.post(
        "/auth/login", json={"username": "authuser", "password": "password123"}
    )
    token = login.json()["access_token"]

    rate_limited = False

    for i in range(35):
        response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

        if response.status_code == 429:
            rate_limited = True
            break

    assert rate_limited
