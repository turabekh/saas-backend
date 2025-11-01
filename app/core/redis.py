from redis.asyncio import Redis, ConnectionPool
from typing import Optional
from .config import settings


redis_pool: Optional[ConnectionPool] = None
redis_client: Optional[Redis] = None


async def init_redis():
    global redis_pool, redis_client
    redis_pool = ConnectionPool.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        max_connections=10,
    )
    redis_client = Redis(connection_pool=redis_pool)


async def close_redis():
    global redis_client, redis_pool
    if redis_client:
        await redis_client.close()
    if redis_pool:
        await redis_pool.disconnect()


async def get_redis() -> Redis:
    return redis_client
