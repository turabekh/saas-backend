import os
import boto3
import magic
from pathlib import Path
from typing import Optional, BinaryIO
from uuid import uuid4
from fastapi import UploadFile, HTTPException, status
from app.core.config import settings


class StorageService:
    def __init__(self):
        self.provider = settings.STORAGE_PROVIDER

        if self.provider == "s3":
            self.s3_client = boto3.client(
                "s3",
                region_name=settings.AWS_S3_REGION,
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                endpoint_url=settings.AWS_S3_ENDPOINT_URL or None,
            )

    def validate_file(self, file: UploadFile) -> None:
        if file.size and file.size > settings.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File size exceeds maximum allowed size of {settings.MAX_FILE_SIZE} bytes",
            )

        file_content = file.file.read(2048)
        file.file.seek(0)

        mime = magic.Magic(mime=True)
        detected_mime = mime.from_buffer(file_content)

        if detected_mime not in settings.allowed_mime_types:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"File type {detected_mime} is not allowed",
            )

    def generate_file_path(self, tenant_id: str, filename: str) -> str:
        file_ext = Path(filename).suffix
        unique_filename = f"{uuid4()}{file_ext}"
        return f"tenants/{tenant_id}/{unique_filename}"

    async def upload_file(
        self,
        file: UploadFile,
        tenant_id: str,
    ) -> dict:
        self.validate_file(file)

        file_path = self.generate_file_path(tenant_id, file.filename)

        if self.provider == "local":
            return await self._upload_local(file, file_path)
        elif self.provider == "s3":
            return await self._upload_s3(file, file_path)
        else:
            raise ValueError(f"Unsupported storage provider: {self.provider}")

    async def _upload_local(self, file: UploadFile, file_path: str) -> dict:
        full_path = Path(settings.STORAGE_LOCAL_PATH) / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)

        content = await file.read()
        with open(full_path, "wb") as f:
            f.write(content)

        print(f"File uploaded to local storage: {full_path}")
        return {
            "file_path": file_path,
            "file_size": len(content),
            "storage_provider": "local",
        }

    async def _upload_s3(self, file: UploadFile, file_path: str) -> dict:
        content = await file.read()

        self.s3_client.put_object(
            Bucket=settings.AWS_S3_BUCKET,
            Key=file_path,
            Body=content,
            ContentType=file.content_type or "application/octet-stream",
        )

        return {
            "file_path": file_path,
            "file_size": len(content),
            "storage_provider": "s3",
        }

    async def get_file(self, file_path: str) -> bytes:
        if self.provider == "local":
            return await self._get_local(file_path)
        elif self.provider == "s3":
            return await self._get_s3(file_path)
        else:
            raise ValueError(f"Unsupported storage provider: {self.provider}")

    async def _get_local(self, file_path: str) -> bytes:
        full_path = Path(settings.STORAGE_LOCAL_PATH) / file_path

        if not full_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found",
            )

        with open(full_path, "rb") as f:
            return f.read()

    async def _get_s3(self, file_path: str) -> bytes:
        try:
            response = self.s3_client.get_object(
                Bucket=settings.AWS_S3_BUCKET,
                Key=file_path,
            )
            return response["Body"].read()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found",
            )

    def generate_presigned_url(
        self,
        file_path: str,
        expiration: int = 3600,
    ) -> str:
        if self.provider == "s3":
            return self.s3_client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": settings.AWS_S3_BUCKET,
                    "Key": file_path,
                },
                ExpiresIn=expiration,
            )
        else:
            return f"/files/download/{file_path}"

    async def delete_file(self, file_path: str) -> None:
        if self.provider == "local":
            await self._delete_local(file_path)
        elif self.provider == "s3":
            await self._delete_s3(file_path)

    async def _delete_local(self, file_path: str) -> None:
        full_path = Path(settings.STORAGE_LOCAL_PATH) / file_path

        if full_path.exists():
            full_path.unlink()

    async def _delete_s3(self, file_path: str) -> None:
        self.s3_client.delete_object(
            Bucket=settings.AWS_S3_BUCKET,
            Key=file_path,
        )


storage_service = StorageService()
