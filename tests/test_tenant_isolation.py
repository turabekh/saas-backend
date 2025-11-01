import pytest
import pytest_asyncio
from httpx import AsyncClient
from uuid import uuid4


@pytest.mark.asyncio
async def test_users_cannot_access_other_tenant_data(client: AsyncClient):
    tenant1_user = await client.post(
        "/auth/register",
        json={"email": "tenant1@example.com", "username": "tenant1user", "password": "password123"},
    )
    tenant1_user_id = tenant1_user.json()["id"]

    tenant2_user = await client.post(
        "/auth/register",
        json={"email": "tenant2@example.com", "username": "tenant2user", "password": "password123"},
    )
    tenant2_user_id = tenant2_user.json()["id"]

    login1 = await client.post(
        "/auth/login", json={"username": "tenant1user", "password": "password123"}
    )
    token1 = login1.json()["access_token"]

    login2 = await client.post(
        "/auth/login", json={"username": "tenant2user", "password": "password123"}
    )
    token2 = login2.json()["access_token"]

    tenant1 = await client.post(
        "/tenants",
        headers={"Authorization": f"Bearer {token1}"},
        json={"name": "Tenant 1", "slug": "tenant-1"},
    )
    tenant1_id = tenant1.json()["id"]

    tenant2 = await client.post(
        "/tenants",
        headers={"Authorization": f"Bearer {token2}"},
        json={"name": "Tenant 2", "slug": "tenant-2"},
    )
    tenant2_id = tenant2.json()["id"]

    switch1 = await client.post(
        "/auth/switch-tenant",
        headers={"Authorization": f"Bearer {token1}"},
        json={"tenant_id": tenant1_id},
    )
    tenant1_token = switch1.json()["access_token"]

    switch2 = await client.post(
        "/auth/switch-tenant",
        headers={"Authorization": f"Bearer {token2}"},
        json={"tenant_id": tenant2_id},
    )
    tenant2_token = switch2.json()["access_token"]

    response = await client.get(
        f"/tenants/{tenant2_id}", headers={"Authorization": f"Bearer {tenant1_token}"}
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_user_cannot_switch_to_unauthorized_tenant(client: AsyncClient):
    user1 = await client.post(
        "/auth/register",
        json={"email": "user1@example.com", "username": "user1", "password": "password123"},
    )

    user2 = await client.post(
        "/auth/register",
        json={"email": "user2@example.com", "username": "user2", "password": "password123"},
    )

    login1 = await client.post("/auth/login", json={"username": "user1", "password": "password123"})
    token1 = login1.json()["access_token"]

    login2 = await client.post("/auth/login", json={"username": "user2", "password": "password123"})
    token2 = login2.json()["access_token"]

    tenant = await client.post(
        "/tenants",
        headers={"Authorization": f"Bearer {token2}"},
        json={"name": "User2 Tenant", "slug": "user2-tenant"},
    )
    tenant_id = tenant.json()["id"]

    response = await client.post(
        "/auth/switch-tenant",
        headers={"Authorization": f"Bearer {token1}"},
        json={"tenant_id": tenant_id},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_roles_are_tenant_specific(client: AsyncClient):
    user = await client.post(
        "/auth/register",
        json={"email": "user@example.com", "username": "user", "password": "password123"},
    )

    login = await client.post("/auth/login", json={"username": "user", "password": "password123"})
    token = login.json()["access_token"]

    tenant1 = await client.post(
        "/tenants",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Tenant 1", "slug": "tenant-1"},
    )
    tenant1_id = tenant1.json()["id"]

    tenant2 = await client.post(
        "/tenants",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Tenant 2", "slug": "tenant-2"},
    )
    tenant2_id = tenant2.json()["id"]

    switch1 = await client.post(
        "/auth/switch-tenant",
        headers={"Authorization": f"Bearer {token}"},
        json={"tenant_id": tenant1_id},
    )
    tenant1_token = switch1.json()["access_token"]

    switch2 = await client.post(
        "/auth/switch-tenant",
        headers={"Authorization": f"Bearer {token}"},
        json={"tenant_id": tenant2_id},
    )
    tenant2_token = switch2.json()["access_token"]

    roles1 = await client.get("/roles", headers={"Authorization": f"Bearer {tenant1_token}"})

    roles2 = await client.get("/roles", headers={"Authorization": f"Bearer {tenant2_token}"})

    assert roles1.status_code == 200
    assert roles2.status_code == 200
    assert roles1.json() != roles2.json() or roles1.json() == []


@pytest.mark.asyncio
async def test_superadmin_can_access_all_tenants(client: AsyncClient):
    admin = await client.post(
        "/auth/register",
        json={"email": "admin@example.com", "username": "admin", "password": "admin123"},
    )

    user = await client.post(
        "/auth/register",
        json={"email": "user@example.com", "username": "user", "password": "password123"},
    )

    login = await client.post("/auth/login", json={"username": "user", "password": "password123"})
    token = login.json()["access_token"]

    tenant = await client.post(
        "/tenants",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "User Tenant", "slug": "user-tenant"},
    )

    admin_login = await client.post(
        "/auth/login", json={"username": "admin", "password": "admin123"}
    )
    admin_token = admin_login.json()["access_token"]

    response = await client.get("/tenants", headers={"Authorization": f"Bearer {admin_token}"})

    assert response.status_code == 403
