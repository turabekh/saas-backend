from slowapi import Limiter
from slowapi.util import get_remote_address
from app.core.config import settings


limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri=settings.REDIS_URL,
    enabled=not settings.TESTING,
)
