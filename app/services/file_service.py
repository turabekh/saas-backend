from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import UploadFile, HTTPException, status
from typing import List, Optional, TYPE_CHECKING
from uuid import UUID
import json
from app.models import File, User
from app.services.storage_service import storage_service
from app.services.base_service import BaseService

if TYPE_CHECKING:
    from app.services.audit_service import AuditService
    from app.services.notification_service import NotificationService


class FileService(BaseService):
    """File service with dependency injection for audit and notification services"""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: Optional["AuditService"] = None,
        notification_service: Optional["NotificationService"] = None,
    ):
        super().__init__(session, audit_service, notification_service)

    async def upload_file(
        self,
        file: UploadFile,
        tenant_id: UUID,
        user_id: UUID,
        is_public: bool = False,
        extra_data: Optional[dict] = None,
        ip_address: Optional[str] = None,
    ) -> File:
        """Upload a file to storage"""

        try:
            # Upload to storage provider
            upload_result = await storage_service.upload_file(
                file=file,
                tenant_id=str(tenant_id),
            )

            # Create file record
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

            # Log audit
            await self.log_audit(
                action="upload",
                resource_type="file",
                status="success",
                tenant_id=tenant_id,
                user_id=user_id,
                resource_id=str(file_record.id),
                details=f"Uploaded file: {file.filename} ({upload_result['file_size']} bytes)",
                ip_address=ip_address,
            )

            # Send notification
            await self.send_notification(
                user_id=user_id,
                tenant_id=tenant_id,
                type="file_uploaded",
                title="File Uploaded",
                message=f"Successfully uploaded {file.filename}",
                action_url=f"/files/{file_record.id}",
                action_label="View File",
                priority="low",
            )

            return file_record

        except Exception as e:
            # Log failed upload
            await self.log_audit(
                action="upload",
                resource_type="file",
                status="failed",
                tenant_id=tenant_id,
                user_id=user_id,
                details=f"Failed to upload file: {file.filename}. Error: {str(e)}",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to upload file: {str(e)}",
            )

    async def get_file(
        self,
        file_id: UUID,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> File:
        """Get a file by ID"""

        result = await self.session.execute(
            select(File).where(
                File.id == file_id,
                File.tenant_id == tenant_id,
            )
        )
        file_record = result.scalar_one_or_none()

        if not file_record:
            await self.log_audit(
                action="get",
                resource_type="file",
                status="failed",
                tenant_id=tenant_id,
                user_id=user_id,
                details=f"File {file_id} not found",
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found",
            )

        # Log access
        await self.log_audit(
            action="read",
            resource_type="file",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            resource_id=str(file_id),
            details=f"Accessed file: {file_record.original_filename}",
        )

        return file_record

    async def list_files(
        self,
        tenant_id: UUID,
        skip: int = 0,
        limit: int = 100,
        user_id: Optional[UUID] = None,
    ) -> List[File]:
        """List all files for a tenant"""

        result = await self.session.execute(
            select(File)
            .where(File.tenant_id == tenant_id)
            .order_by(File.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        files = list(result.scalars().all())

        # Log audit
        await self.log_audit(
            action="list",
            resource_type="file",
            status="success",
            tenant_id=tenant_id,
            user_id=user_id,
            details=f"Listed {len(files)} files",
        )

        return files

    async def download_file(
        self,
        file_id: UUID,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> bytes:
        """Download a file's content"""

        file_record = await self.get_file(file_id, tenant_id, user_id)

        try:
            file_content = await storage_service.get_file(file_record.file_path)

            # Log download
            await self.log_audit(
                action="download",
                resource_type="file",
                status="success",
                tenant_id=tenant_id,
                user_id=user_id,
                resource_id=str(file_id),
                details=f"Downloaded file: {file_record.original_filename}",
                ip_address=ip_address,
            )

            # Get uploader info
            if file_record.uploaded_by != user_id:
                result = await self.session.execute(select(User).where(User.id == user_id))
                downloader = result.scalar_one_or_none()

                # Notify uploader about download
                if downloader:
                    await self.send_notification(
                        user_id=file_record.uploaded_by,
                        tenant_id=tenant_id,
                        type="file_downloaded",
                        title="File Downloaded",
                        message=f"{downloader.username} downloaded your file: {file_record.original_filename}",
                        action_url=f"/files/{file_record.id}",
                        action_label="View File",
                        priority="low",
                    )

            return file_content

        except Exception as e:
            await self.log_audit(
                action="download",
                resource_type="file",
                status="failed",
                tenant_id=tenant_id,
                user_id=user_id,
                resource_id=str(file_id),
                details=f"Failed to download file: {str(e)}",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to download file: {str(e)}",
            )

    async def delete_file(
        self,
        file_id: UUID,
        tenant_id: UUID,
        user_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> None:
        """Delete a file"""

        file_record = await self.get_file(file_id, tenant_id, user_id)

        try:
            # Delete from storage
            await storage_service.delete_file(file_record.file_path)

            # Delete database record
            await self.session.delete(file_record)
            await self.session.commit()

            # Log audit
            await self.log_audit(
                action="delete",
                resource_type="file",
                status="success",
                tenant_id=tenant_id,
                user_id=user_id,
                resource_id=str(file_id),
                details=f"Deleted file: {file_record.original_filename}",
                ip_address=ip_address,
            )

            # Send notification
            await self.send_notification(
                user_id=user_id,
                tenant_id=tenant_id,
                type="file_deleted",
                title="File Deleted",
                message=f"Successfully deleted {file_record.original_filename}",
                priority="low",
            )

        except Exception as e:
            await self.log_audit(
                action="delete",
                resource_type="file",
                status="failed",
                tenant_id=tenant_id,
                user_id=user_id,
                resource_id=str(file_id),
                details=f"Failed to delete file: {str(e)}",
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to delete file: {str(e)}",
            )

    def get_download_url(self, file_record: File, expiration: int = 3600) -> str:
        """Generate a presigned download URL"""

        if file_record.is_public:
            return storage_service.generate_presigned_url(
                file_record.file_path,
                expiration=expiration,
            )
        return storage_service.generate_presigned_url(
            file_record.file_path,
            expiration=expiration,
        )

    async def share_file(
        self,
        file_id: UUID,
        tenant_id: UUID,
        shared_by_user_id: UUID,
        shared_with_user_id: UUID,
        message: Optional[str] = None,
    ):
        """Share a file with another user"""

        file_record = await self.get_file(file_id, tenant_id, shared_by_user_id)

        # Get user info
        result = await self.session.execute(select(User).where(User.id == shared_by_user_id))
        sharer = result.scalar_one()

        # Log audit
        await self.log_audit(
            action="share",
            resource_type="file",
            status="success",
            tenant_id=tenant_id,
            user_id=shared_by_user_id,
            resource_id=str(file_id),
            details=f"{sharer.username} shared {file_record.original_filename} with user {shared_with_user_id}",
        )

        # Send notification to recipient
        await self.send_notification(
            user_id=shared_with_user_id,
            tenant_id=tenant_id,
            type="file_shared",
            title="File Shared With You",
            message=f"{sharer.username} shared a file with you: {file_record.original_filename}"
            + (f"\n\nMessage: {message}" if message else ""),
            action_url=f"/files/{file_record.id}",
            action_label="View File",
            priority="normal",
        )
