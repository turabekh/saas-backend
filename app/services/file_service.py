from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import UploadFile, HTTPException, status
from typing import List, Optional
from uuid import UUID
import json
from app.models import File
from app.services.storage_service import storage_service


class FileService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upload_file(
        self,
        file: UploadFile,
        tenant_id: UUID,
        user_id: UUID,
        is_public: bool = False,
        extra_data: Optional[dict] = None,
    ) -> File:
        upload_result = await storage_service.upload_file(
            file=file,
            tenant_id=str(tenant_id),
        )

        file_record = File(
            tenant_id=tenant_id,
            uploaded_by=user_id,
            filename=upload_result["file_path"].split("/")[-1],
            original_filename=file.filename,
            file_path=upload_result["file_path"],
            file_size=upload_result["file_size"],
            mime_type=file.content_type or "application/octet-stream",
            storage_provider=upload_result["storage_provider"],
            is_public=is_public,
            extra_data=json.dumps(extra_data) if extra_data else None,
        )

        self.session.add(file_record)
        await self.session.commit()
        await self.session.refresh(file_record)

        return file_record

    async def get_file(self, file_id: UUID, tenant_id: UUID) -> File:
        result = await self.session.execute(
            select(File).where(
                File.id == file_id,
                File.tenant_id == tenant_id,
            )
        )
        file_record = result.scalar_one_or_none()

        if not file_record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found",
            )

        return file_record

    async def list_files(
        self,
        tenant_id: UUID,
        skip: int = 0,
        limit: int = 100,
    ) -> List[File]:
        result = await self.session.execute(
            select(File)
            .where(File.tenant_id == tenant_id)
            .order_by(File.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def delete_file(self, file_id: UUID, tenant_id: UUID) -> None:
        file_record = await self.get_file(file_id, tenant_id)

        await storage_service.delete_file(file_record.file_path)

        await self.session.delete(file_record)
        await self.session.commit()

    def get_download_url(self, file_record: File, expiration: int = 3600) -> str:
        if file_record.is_public:
            return storage_service.generate_presigned_url(
                file_record.file_path,
                expiration=expiration,
            )
        return storage_service.generate_presigned_url(
            file_record.file_path,
            expiration=expiration,
        )
