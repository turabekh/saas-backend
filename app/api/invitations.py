from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
from app.core.database import get_session
from app.core.dependencies import (
    get_current_user,
    get_current_tenant,
    get_invitation_service,
    get_auth_service,
)
from app.schemas import (
    InvitationCreate,
    InvitationResponse,
    InvitationAccept,
    Token,
)
from app.services import InvitationService, AuthService
from app.models import User, Tenant


router = APIRouter(prefix="/invitations", tags=["Invitations"])


@router.post("", response_model=InvitationResponse, status_code=status.HTTP_201_CREATED)
async def create_invitation(
    invitation_data: InvitationCreate,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    invitation_service: InvitationService = Depends(get_invitation_service),
):
    """Create a new invitation"""
    return await invitation_service.create_invitation(
        current_tenant.id,
        invitation_data,
        current_user.id,
    )


@router.get("", response_model=List[InvitationResponse])
async def list_invitations(
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    invitation_service: InvitationService = Depends(get_invitation_service),
):
    """List all invitations for current tenant"""
    return await invitation_service.list_invitations(
        current_tenant.id,
        current_user_id=current_user.id,
    )


@router.post("/accept", response_model=Token)
async def accept_invitation(
    accept_data: InvitationAccept,
    invitation_service: InvitationService = Depends(get_invitation_service),
    auth_service: AuthService = Depends(get_auth_service),
):
    """Accept an invitation and create/activate user account"""
    user = await invitation_service.accept_invitation(accept_data)

    # Get user's tenants and create tokens
    tenant_ids = await auth_service.get_user_tenants(user.id)
    tenant_id = tenant_ids[0] if tenant_ids else None

    return await auth_service.create_tokens(user, tenant_id)


@router.delete("/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_invitation(
    invitation_id: UUID,
    current_user: User = Depends(get_current_user),
    invitation_service: InvitationService = Depends(get_invitation_service),
):
    """Cancel an invitation"""
    await invitation_service.cancel_invitation(
        invitation_id,
        current_user_id=current_user.id,
    )
