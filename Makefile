.PHONY: help build up down restart logs shell migrate migration seed test dev prod clean deploy backup

help:
	@echo "Available commands:"
	@echo "  make build           Build Docker images"
	@echo "  make dev             Start development environment"
	@echo "  make prod            Start production environment"
	@echo "  make up              Start all services (default)"
	@echo "  make down            Stop all services"
	@echo "  make restart         Restart all services"
	@echo "  make logs            View logs"
	@echo "  make shell           Open shell in api container"
	@echo "  make migrate         Run database migrations"
	@echo "  make migration       Create new migration (use: make migration message='name')"
	@echo "  make seed            Seed database with initial data"
	@echo "  make test            Run tests"
	@echo "  make clean           Remove all containers and volumes"
	@echo "  make deploy          Deploy to production"
	@echo "  make backup          Backup database"
	@echo "  make testdb          Start a temporary test database"

build:
	docker-compose build

dev:
	docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d

prod:
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

up:
	docker-compose up -d

down:
	docker-compose down

restart:
	docker-compose restart

logs:
	docker-compose logs -f

shell:
	docker-compose exec api bash

migrate:
	docker-compose exec api alembic upgrade head

migration:
	docker-compose exec api alembic revision --autogenerate -m "$(message)"

seed:
	docker-compose exec api python -m scripts.seed

test:
	docker-compose exec -e TESTING=True -e ENABLE_AUDIT=False api pytest

testdb:
	docker-compose exec db psql -U postgres -c "CREATE DATABASE multitenant_test;"

clean:
	docker-compose down -v
	docker system prune -f

deploy:
	git pull origin main
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml pull
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
	docker-compose exec api alembic upgrade head

backup:
	docker-compose exec db pg_dump -U postgres multitenant_prod > backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "Backup created: backup_$(shell date +%Y%m%d_%H%M%S).sql"