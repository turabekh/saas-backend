from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant, require_superadmin
from app.schemas import AuditLogResponse
from app.services import AuditService
from app.models import User, Tenant


router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@router.get("/logs", response_model=List[AuditLogResponse])
async def get_audit_logs(
    user_id: Optional[UUID] = Query(None),
    action: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    audit_service = AuditService(session)

    if current_tenant:
        return await audit_service.get_logs(
            tenant_id=current_tenant.id,
            user_id=user_id,
            action=action,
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
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(require_superadmin),
    session: AsyncSession = Depends(get_session),
):
    audit_service = AuditService(session)
    return await audit_service.get_logs(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        skip=skip,
        limit=limit,
    )
