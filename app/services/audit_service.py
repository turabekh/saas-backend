from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from app.models import AuditLog


class AuditService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def log(
        self,
        action: str,
        resource_type: str,
        status: str = "success",
        tenant_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        resource_id: Optional[str] = None,
        details: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ):
        audit_log = AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent,
            status=status,
        )

        self.session.add(audit_log)
        await self.session.commit()
        await self.session.refresh(audit_log)

        return audit_log

    async def get_logs(
        self,
        tenant_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AuditLog]:
        query = select(AuditLog)

        if tenant_id:
            query = query.where(AuditLog.tenant_id == tenant_id)
        if user_id:
            query = query.where(AuditLog.user_id == user_id)
        if action:
            query = query.where(AuditLog.action == action)
        if resource_type:
            query = query.where(AuditLog.resource_type == resource_type)
        if status:
            query = query.where(AuditLog.status == status)
        if start_date:
            query = query.where(AuditLog.created_at >= start_date)
        if end_date:
            query = query.where(AuditLog.created_at <= end_date)

        query = query.order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_log_count(
        self,
        tenant_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> int:
        """Get total count of logs matching filters"""
        query = select(func.count(AuditLog.id))

        if tenant_id:
            query = query.where(AuditLog.tenant_id == tenant_id)
        if user_id:
            query = query.where(AuditLog.user_id == user_id)
        if action:
            query = query.where(AuditLog.action == action)
        if resource_type:
            query = query.where(AuditLog.resource_type == resource_type)
        if status:
            query = query.where(AuditLog.status == status)
        if start_date:
            query = query.where(AuditLog.created_at >= start_date)
        if end_date:
            query = query.where(AuditLog.created_at <= end_date)

        result = await self.session.execute(query)
        return result.scalar_one()

    async def get_log_stats(self, tenant_id: UUID, days: int = 7) -> Dict[str, Any]:
        """Get statistics for dashboard"""
        start_date = datetime.utcnow() - timedelta(days=days)

        # Total logs
        total_query = select(func.count(AuditLog.id)).where(
            and_(
                AuditLog.tenant_id == tenant_id,
                AuditLog.created_at >= start_date,
            )
        )
        total_result = await self.session.execute(total_query)
        total_logs = total_result.scalar_one()

        # Logs by action
        action_query = (
            select(AuditLog.action, func.count(AuditLog.id).label("count"))
            .where(
                and_(
                    AuditLog.tenant_id == tenant_id,
                    AuditLog.created_at >= start_date,
                )
            )
            .group_by(AuditLog.action)
        )

        action_result = await self.session.execute(action_query)
        actions = {row[0]: row[1] for row in action_result.all()}

        # Logs by resource type
        resource_query = (
            select(AuditLog.resource_type, func.count(AuditLog.id).label("count"))
            .where(
                and_(
                    AuditLog.tenant_id == tenant_id,
                    AuditLog.created_at >= start_date,
                )
            )
            .group_by(AuditLog.resource_type)
        )

        resource_result = await self.session.execute(resource_query)
        resources = {row[0]: row[1] for row in resource_result.all()}

        # Logs by status
        status_query = (
            select(AuditLog.status, func.count(AuditLog.id).label("count"))
            .where(
                and_(
                    AuditLog.tenant_id == tenant_id,
                    AuditLog.created_at >= start_date,
                )
            )
            .group_by(AuditLog.status)
        )

        status_result = await self.session.execute(status_query)
        statuses = {row[0]: row[1] for row in status_result.all()}

        # Top users by activity
        user_query = (
            select(AuditLog.user_id, func.count(AuditLog.id).label("count"))
            .where(
                and_(
                    AuditLog.tenant_id == tenant_id,
                    AuditLog.created_at >= start_date,
                    AuditLog.user_id.isnot(None),
                )
            )
            .group_by(AuditLog.user_id)
            .order_by(func.count(AuditLog.id).desc())
            .limit(5)
        )

        user_result = await self.session.execute(user_query)
        top_users = [{"user_id": str(row[0]), "count": row[1]} for row in user_result.all()]

        return {
            "total_logs": total_logs,
            "actions": actions,
            "resources": resources,
            "statuses": statuses,
            "top_users": top_users,
            "period_days": days,
        }
