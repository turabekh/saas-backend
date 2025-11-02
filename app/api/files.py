from fastapi import APIRouter, Depends, UploadFile, File as FastAPIFile, Query, status, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
import io
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant, get_file_service
from app.schemas import FileUploadResponse, FileListResponse
from app.services import FileService
from app.models import User, Tenant


router = APIRouter(prefix="/files", tags=["Files"])


def get_client_ip(request: Request) -> str:
    """Get client IP from request"""
    if forwarded := request.headers.get("X-Forwarded-For"):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/upload", response_model=FileUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    request: Request,
    file: UploadFile = FastAPIFile(...),
    is_public: bool = Query(False),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    file_service: FileService = Depends(get_file_service),
):
    """Upload a new file"""
    ip_address = get_client_ip(request)

    file_record = await file_service.upload_file(
        file=file,
        tenant_id=current_tenant.id,
        user_id=current_user.id,
        is_public=is_public,
        ip_address=ip_address,
    )

    download_url = file_service.get_download_url(file_record)

    return FileUploadResponse(
        id=file_record.id,
        filename=file_record.filename,
        original_filename=file_record.original_filename,
        file_size=file_record.file_size,
        mime_type=file_record.mime_type,
        is_public=file_record.is_public,
        download_url=download_url,
        created_at=file_record.created_at,
    )


@router.get("", response_model=List[FileListResponse])
async def list_files(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    file_service: FileService = Depends(get_file_service),
):
    """List all files in current tenant"""
    return await file_service.list_files(
        tenant_id=current_tenant.id,
        skip=skip,
        limit=limit,
        user_id=current_user.id,
    )


@router.get("/{file_id}", response_model=FileUploadResponse)
async def get_file_info(
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    file_service: FileService = Depends(get_file_service),
):
    """Get file information"""
    file_record = await file_service.get_file(
        file_id,
        current_tenant.id,
        current_user.id,
    )
    download_url = file_service.get_download_url(file_record)

    return FileUploadResponse(
        id=file_record.id,
        filename=file_record.filename,
        original_filename=file_record.original_filename,
        file_size=file_record.file_size,
        mime_type=file_record.mime_type,
        is_public=file_record.is_public,
        download_url=download_url,
        created_at=file_record.created_at,
    )


@router.get("/{file_id}/download")
async def download_file(
    request: Request,
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    file_service: FileService = Depends(get_file_service),
):
    """Download a file"""
    ip_address = get_client_ip(request)

    file_record = await file_service.get_file(
        file_id,
        current_tenant.id,
        current_user.id,
    )

    file_content = await file_service.download_file(
        file_id,
        current_tenant.id,
        current_user.id,
        ip_address,
    )

    return StreamingResponse(
        io.BytesIO(file_content),
        media_type=file_record.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{file_record.original_filename}"'},
    )


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    request: Request,
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    file_service: FileService = Depends(get_file_service),
):
    """Delete a file"""
    ip_address = get_client_ip(request)

    await file_service.delete_file(
        file_id,
        current_tenant.id,
        current_user.id,
        ip_address,
    )


@router.post("/{file_id}/share/{user_id}", status_code=status.HTTP_200_OK)
async def share_file(
    file_id: UUID,
    user_id: UUID,
    message: str = Query(None),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    file_service: FileService = Depends(get_file_service),
):
    """Share a file with another user"""
    await file_service.share_file(
        file_id=file_id,
        tenant_id=current_tenant.id,
        shared_by_user_id=current_user.id,
        shared_with_user_id=user_id,
        message=message,
    )
    return {"message": "File shared successfully"}
