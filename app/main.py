from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.config import settings
from app.core.database import init_db
from app.core.redis import init_redis, close_redis
from app.core.rate_limit import limiter
from app.middleware import TenantMiddleware, AuditMiddleware
from app.api import (
    auth_router,
    websocket_router,
    tenants_router,
    permissions_router,
    roles_router,
    audit_router,
    invitations_router,
    files_router,
    advanced_permissions_router,
    users_router,
    dashboard_router,
    notifications_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await init_redis()
    yield
    await close_redis()


app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AuditMiddleware)
app.add_middleware(TenantMiddleware)

app.include_router(auth_router)
app.include_router(websocket_router)
app.include_router(tenants_router)
app.include_router(permissions_router)
app.include_router(roles_router)
app.include_router(audit_router)
app.include_router(invitations_router)
app.include_router(files_router)
app.include_router(advanced_permissions_router)
app.include_router(users_router)
app.include_router(dashboard_router)
app.include_router(notifications_router)


@app.get("/")
async def root():
    return {"message": "Multi-Tenant FastAPI Application"}


@app.get("/health")
async def health():
    return {"status": "ok"}
