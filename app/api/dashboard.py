from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, cast, Date
from datetime import datetime, timedelta
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant
from app.models import User, File, Invitation, AuditLog, UserTenantRole, Tenant


router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
async def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    """Get dashboard statistics"""

    if not current_tenant:
        return {"error": "No tenant selected"}

    # Total users in tenant
    user_count_query = select(func.count(UserTenantRole.user_id)).where(
        UserTenantRole.tenant_id == current_tenant.id
    )
    user_count_result = await session.execute(user_count_query)
    total_users = user_count_result.scalar_one()

    # Total files
    file_count_query = select(func.count(File.id)).where(File.tenant_id == current_tenant.id)
    file_count_result = await session.execute(file_count_query)
    total_files = file_count_result.scalar_one()

    # Total storage used (in bytes)
    storage_query = select(func.coalesce(func.sum(File.file_size), 0)).where(
        File.tenant_id == current_tenant.id
    )
    storage_result = await session.execute(storage_query)
    total_storage = storage_result.scalar_one()

    # Pending invitations
    invitation_count_query = select(func.count(Invitation.id)).where(
        and_(
            Invitation.tenant_id == current_tenant.id,
            Invitation.status == "pending",
        )
    )
    invitation_count_result = await session.execute(invitation_count_query)
    pending_invitations = invitation_count_result.scalar_one()

    # Activity in last 7 days
    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    activity_query = select(func.count(AuditLog.id)).where(
        and_(
            AuditLog.tenant_id == current_tenant.id,
            AuditLog.created_at >= seven_days_ago,
        )
    )
    activity_result = await session.execute(activity_query)
    recent_activity = activity_result.scalar_one()

    # New users this month
    first_of_month = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    new_users_query = select(func.count(UserTenantRole.id)).where(
        and_(
            UserTenantRole.tenant_id == current_tenant.id,
            UserTenantRole.created_at >= first_of_month,
        )
    )
    new_users_result = await session.execute(new_users_query)
    new_users_this_month = new_users_result.scalar_one()

    return {
        "total_users": total_users,
        "total_files": total_files,
        "total_storage": total_storage,
        "pending_invitations": pending_invitations,
        "recent_activity": recent_activity,
        "new_users_this_month": new_users_this_month,
    }


@router.get("/activity-chart")
async def get_activity_chart(
    days: int = 7,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    """Get activity data for chart"""

    if not current_tenant:
        return {"data": []}

    start_date = datetime.utcnow() - timedelta(days=days)

    query = (
        select(
            cast(AuditLog.created_at, Date).label("date"), func.count(AuditLog.id).label("count")
        )
        .where(
            and_(
                AuditLog.tenant_id == current_tenant.id,
                AuditLog.created_at >= start_date,
            )
        )
        .group_by(cast(AuditLog.created_at, Date))
        .order_by(cast(AuditLog.created_at, Date))
    )

    result = await session.execute(query)
    data = [{"date": str(row[0]), "count": row[1]} for row in result.all()]

    return {"data": data}
