from fastapi import APIRouter, Depends, UploadFile, File as FastAPIFile, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
import io
from app.core.database import get_session
from app.core.dependencies import get_current_user, get_current_tenant
from app.schemas import FileUploadResponse, FileListResponse
from app.services import FileService, storage_service
from app.models import User, Tenant


router = APIRouter(prefix="/files", tags=["Files"])


@router.post("/upload", response_model=FileUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile = FastAPIFile(...),
    is_public: bool = Query(False),
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    file_service = FileService(session)
    file_record = await file_service.upload_file(
        file=file,
        tenant_id=current_tenant.id,
        user_id=current_user.id,
        is_public=is_public,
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
    session: AsyncSession = Depends(get_session),
):
    file_service = FileService(session)
    return await file_service.list_files(
        tenant_id=current_tenant.id,
        skip=skip,
        limit=limit,
    )


@router.get("/{file_id}", response_model=FileUploadResponse)
async def get_file_info(
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    file_service = FileService(session)
    file_record = await file_service.get_file(file_id, current_tenant.id)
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
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    """Download a file"""
    file_service = FileService(session)
    file_record = await file_service.get_file(file_id, current_tenant.id)

    file_content = await storage_service.get_file(file_record.file_path)

    return StreamingResponse(
        io.BytesIO(file_content),
        media_type=file_record.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{file_record.original_filename}"'},
    )


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_file(
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
):
    file_service = FileService(session)
    await file_service.delete_file(file_id, current_tenant.id)
