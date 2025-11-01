# FastAPI Multi-Tenant Application

A production-ready multi-tenant FastAPI application with PostgreSQL, Redis, Celery, and WebSocket support.

## Features

- 🏢 Multi-tenancy with tenant isolation
- 🔐 JWT authentication with multiple providers
- 👥 Role-based access control (RBAC)
- 🔌 WebSocket support for real-time features
- 📋 Background tasks with Celery
- 🐳 Docker & Docker Compose ready
- 📊 PostgreSQL with async SQLAlchemy
- ⚡ Redis for caching and task queue

## Tech Stack

- **FastAPI** - Modern async web framework
- **SQLModel + SQLAlchemy 2.0** - ORM with Pydantic integration
- **PostgreSQL** - Primary database
- **Redis** - Caching and message broker
- **Celery** - Distributed task queue
- **Alembic** - Database migrations
- **Docker** - Containerization

## Setup

Coming soon...

## Project Structure
```
├── app/
│   ├── main.py          # FastAPI application entry point
│   ├── core/            # Configuration, security, dependencies
│   ├── models/          # SQLModel database models
│   ├── api/             # API endpoints/routers
│   ├── services/        # Business logic layer
│   ├── middleware/      # Custom middleware (tenant context, etc.)
│   ├── websockets/      # WebSocket handlers
│   └── celery/          # Celery tasks and config
├── alembic/             # Database migrations
├── tests/               # Test suite
└── docker/              # Docker configuration files
```
