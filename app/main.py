from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.database import init_db
from app.core.redis import init_redis, close_redis
from app.middleware import TenantMiddleware
from app.api import auth_router, websocket_router, tenants_router, permissions_router, roles_router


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

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(TenantMiddleware)

app.include_router(auth_router)
app.include_router(websocket_router)
app.include_router(tenants_router)
app.include_router(permissions_router)
app.include_router(roles_router)


@app.get("/")
async def root():
    return {"message": "Multi-Tenant FastAPI Application"}


@app.get("/health")
async def health():
    return {"status": "ok"}
