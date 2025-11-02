from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from app.core.database import get_session
from app.core.dependencies import (
    get_current_user,
    get_current_tenant,
    require_superadmin,
    get_audit_service,
)
from app.schemas import AuditLogResponse
from app.services import AuditService
from app.models import User, Tenant


router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@router.get("/logs", response_model=List[AuditLogResponse])
async def get_audit_logs(
    user_id: Optional[UUID] = Query(None),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Get audit logs for current tenant"""
    if current_tenant:
        return await audit_service.get_logs(
            tenant_id=current_tenant.id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            status=status,
            start_date=start_date,
            end_date=end_date,
            skip=skip,
            limit=limit,
        )
    else:
        return []


@router.get("/logs/all", response_model=List[AuditLogResponse])
async def get_all_audit_logs(
    tenant_id: Optional[UUID] = Query(None),
    user_id: Optional[UUID] = Query(None),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(require_superadmin),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Get all audit logs across all tenants (superadmin only)"""
    return await audit_service.get_logs(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        status=status,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )


@router.get("/count")
async def get_audit_log_count(
    user_id: Optional[UUID] = Query(None),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Get total count of audit logs"""
    if current_tenant:
        count = await audit_service.get_log_count(
            tenant_id=current_tenant.id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            status=status,
            start_date=start_date,
            end_date=end_date,
        )
        return {"count": count}
    else:
        return {"count": 0}


@router.get("/stats")
async def get_audit_log_stats(
    days: int = Query(7, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    audit_service: AuditService = Depends(get_audit_service),
):
    """Get audit log statistics for dashboard"""
    if not current_tenant:
        return {"error": "No tenant selected"}

    return await audit_service.get_log_stats(
        tenant_id=current_tenant.id,
        days=days,
    )
