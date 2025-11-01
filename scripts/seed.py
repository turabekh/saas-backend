import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models import User, Tenant, UserTenant, Permission, Role, RolePermission, UserTenantRole
from uuid import uuid4


async def seed_permissions(session: AsyncSession):
    permissions_data = [
        {
            "name": "users.create",
            "description": "Create users",
            "resource": "users",
            "action": "create",
        },
        {"name": "users.read", "description": "Read users", "resource": "users", "action": "read"},
        {
            "name": "users.update",
            "description": "Update users",
            "resource": "users",
            "action": "update",
        },
        {
            "name": "users.delete",
            "description": "Delete users",
            "resource": "users",
            "action": "delete",
        },
        {
            "name": "roles.create",
            "description": "Create roles",
            "resource": "roles",
            "action": "create",
        },
        {"name": "roles.read", "description": "Read roles", "resource": "roles", "action": "read"},
        {
            "name": "roles.update",
            "description": "Update roles",
            "resource": "roles",
            "action": "update",
        },
        {
            "name": "roles.delete",
            "description": "Delete roles",
            "resource": "roles",
            "action": "delete",
        },
        {
            "name": "tenants.create",
            "description": "Create tenants",
            "resource": "tenants",
            "action": "create",
        },
        {
            "name": "tenants.read",
            "description": "Read tenants",
            "resource": "tenants",
            "action": "read",
        },
        {
            "name": "tenants.update",
            "description": "Update tenants",
            "resource": "tenants",
            "action": "update",
        },
        {
            "name": "tenants.delete",
            "description": "Delete tenants",
            "resource": "tenants",
            "action": "delete",
        },
    ]

    permissions = []
    for perm_data in permissions_data:
        permission = Permission(**perm_data)
        session.add(permission)
        permissions.append(permission)

    await session.flush()
    return permissions


async def seed_superadmin(session: AsyncSession):
    superadmin = User(
        email="admin@example.com",
        username="admin",
        hashed_password=get_password_hash("admin123"),
        is_superadmin=True,
        is_active=True,
    )
    session.add(superadmin)
    await session.flush()
    return superadmin


async def seed_tenants(session: AsyncSession):
    tenant1 = Tenant(
        name="Acme Corp",
        slug="acme-corp",
        is_active=True,
    )

    tenant2 = Tenant(
        name="Tech Solutions",
        slug="tech-solutions",
        is_active=True,
    )

    session.add(tenant1)
    session.add(tenant2)
    await session.flush()

    return [tenant1, tenant2]


async def seed_users(session: AsyncSession, tenants):
    user1 = User(
        email="user1@example.com",
        username="user1",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )

    user2 = User(
        email="user2@example.com",
        username="user2",
        hashed_password=get_password_hash("password123"),
        is_active=True,
    )

    session.add(user1)
    session.add(user2)
    await session.flush()

    user_tenant1 = UserTenant(
        user_id=user1.id,
        tenant_id=tenants[0].id,
        is_active=True,
    )

    user_tenant2 = UserTenant(
        user_id=user1.id,
        tenant_id=tenants[1].id,
        is_active=True,
    )

    user_tenant3 = UserTenant(
        user_id=user2.id,
        tenant_id=tenants[0].id,
        is_active=True,
    )

    session.add(user_tenant1)
    session.add(user_tenant2)
    session.add(user_tenant3)
    await session.flush()

    return [user1, user2]


async def seed_roles(session: AsyncSession, tenants, permissions):
    admin_role = Role(
        tenant_id=tenants[0].id,
        name="Admin",
        description="Full access to tenant resources",
    )

    member_role = Role(
        tenant_id=tenants[0].id,
        name="Member",
        description="Basic member access",
    )

    session.add(admin_role)
    session.add(member_role)
    await session.flush()

    for permission in permissions[:8]:
        role_perm = RolePermission(
            role_id=admin_role.id,
            permission_id=permission.id,
        )
        session.add(role_perm)

    for permission in permissions[4:6]:
        role_perm = RolePermission(
            role_id=member_role.id,
            permission_id=permission.id,
        )
        session.add(role_perm)

    await session.flush()
    return [admin_role, member_role]


async def seed_user_roles(session: AsyncSession, users, tenants, roles):
    user_role1 = UserTenantRole(
        user_id=users[0].id,
        tenant_id=tenants[0].id,
        role_id=roles[0].id,
    )

    user_role2 = UserTenantRole(
        user_id=users[1].id,
        tenant_id=tenants[0].id,
        role_id=roles[1].id,
    )

    session.add(user_role1)
    session.add(user_role2)
    await session.flush()


async def main():
    async with AsyncSessionLocal() as session:
        try:
            print("Seeding permissions...")
            permissions = await seed_permissions(session)

            print("Seeding superadmin...")
            superadmin = await seed_superadmin(session)

            print("Seeding tenants...")
            tenants = await seed_tenants(session)

            print("Seeding users...")
            users = await seed_users(session, tenants)

            print("Seeding roles...")
            roles = await seed_roles(session, tenants, permissions)

            print("Seeding user roles...")
            await seed_user_roles(session, users, tenants, roles)

            await session.commit()

            print("\n✅ Database seeded successfully!")
            print("\nCredentials:")
            print("Superadmin - username: admin, password: admin123")
            print("User 1 - username: user1, password: password123")
            print("User 2 - username: user2, password: password123")

        except Exception as e:
            await session.rollback()
            print(f"\n❌ Error seeding database: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(main())
