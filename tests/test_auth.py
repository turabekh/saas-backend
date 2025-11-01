import pytest
import pytest_asyncio
from httpx import AsyncClient
from app.models import User
from app.core.security import get_password_hash
from app.core.database import get_session


@pytest.mark.asyncio
async def test_register_user(client: AsyncClient):
    response = await client.post(
        "/auth/register",
        json={"email": "test@example.com", "username": "testuser", "password": "password123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "test@example.com"
    assert data["username"] == "testuser"
    assert "id" in data


@pytest.mark.asyncio
async def test_register_duplicate_user(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "existing@example.com", "username": "existing", "password": "password123"},
    )

    response = await client.post(
        "/auth/register",
        json={"email": "existing@example.com", "username": "newuser", "password": "password123"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_login_user(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "login@example.com", "username": "loginuser", "password": "password123"},
    )

    response = await client.post(
        "/auth/login", json={"username": "loginuser", "password": "password123"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_invalid_credentials(client: AsyncClient):
    response = await client.post(
        "/auth/login", json={"username": "nonexistent", "password": "wrongpassword"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_me(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "me@example.com", "username": "meuser", "password": "password123"},
    )

    login_response = await client.post(
        "/auth/login", json={"username": "meuser", "password": "password123"}
    )
    token = login_response.json()["access_token"]

    response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "meuser"
    assert data["email"] == "me@example.com"
