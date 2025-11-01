from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant
from app.schemas import InvitationCreate, InvitationResponse, InvitationAccept, UserResponse, Token
from app.services import InvitationService, AuthService
from app.models import User, Tenant


router = APIRouter(prefix="/invitations", tags=["Invitations"])


@router.post("", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
async def create_invitation(
    invitation_data: InvitationCreate,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    invitation_service = InvitationService(session)
    return await invitation_service.create_invitation(
        current_tenant.id,
        invitation_data,
        current_user.id,
    )


@router.get("", response_model=List[InvitationResponse])
async def list_invitations(
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    invitation_service = InvitationService(session)
    return await invitation_service.list_invitations(current_tenant.id)


@router.post("/accept", response_model=Token)
async def accept_invitation(
    accept_data: InvitationAccept,
    session: AsyncSession = Depends(get_session),
):
    invitation_service = InvitationService(session)
    user = await invitation_service.accept_invitation(accept_data)

    auth_service = AuthService(session)
    tenant_ids = await auth_service.get_user_tenants(user.id)
    tenant_id = tenant_ids[0] if tenant_ids else None

    return await auth_service.create_tokens(user, tenant_id)


@router.delete("/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_invitation(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    invitation_service = InvitationService(session)
    await invitation_service.cancel_invitation(invitation_id)
