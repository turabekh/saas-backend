from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    APP_NAME: str = "MultiTenant API"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    TESTING: bool = False
    ENABLE_AUDIT: bool = True

    DATABASE_URL: str
    DATABASE_ECHO: bool = False

    REDIS_URL: str

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CELERY_BROKER_URL: str
    CELERY_RESULT_BACKEND: str

    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:8000"

    EMAIL_PROVIDER: str = "smtp"
    EMAIL_FROM: str = "noreply@example.com"
    EMAIL_FROM_NAME: str = "MultiTenant API"

    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_TLS: bool = True

    SENDGRID_API_KEY: str = ""
    AWS_SES_REGION: str = "us-east-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""

    FRONTEND_URL: str = "http://localhost:3000"

    STORAGE_PROVIDER: str = "local"
    STORAGE_LOCAL_PATH: str = "/app/storage"

    AWS_S3_BUCKET: str = ""
    AWS_S3_REGION: str = "us-east-1"
    AWS_S3_ENDPOINT_URL: str = ""

    MAX_FILE_SIZE: int = 10485760
    ALLOWED_FILE_TYPES: str = (
        "image/jpeg,image/png,image/gif,image/webp,application/pdf,text/plain,application/json"
    )

    @property
    def cors_origins(self) -> List[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]

    @property
    def allowed_mime_types(self) -> List[str]:
        return [mime.strip() for mime in self.ALLOWED_FILE_TYPES.split(",")]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
