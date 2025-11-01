# Production Deployment Guide

## Prerequisites

- Ubuntu 20.04+ server
- Docker & Docker Compose installed
- Domain name with DNS configured
- SSL certificates (Let's Encrypt recommended)

## Initial Setup

### 1. Server Preparation

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Create deployment directory
sudo mkdir -p /opt/multitenant-api
sudo chown $USER:$USER /opt/multitenant-api
```

### 2. Clone Repository

```bash
cd /opt/multitenant-api
git clone <your-repo-url> .
```

### 3. Configure Environment

```bash
# Copy production environment template
cp .env.production.example .env

# Edit with your values
nano .env
```

**Critical: Update these values:**

- `JWT_SECRET_KEY` - Generate with: `openssl rand -hex 32`
- `DATABASE_URL` - Use strong database password
- `REDIS_URL` - Use strong Redis password
- `ALLOWED_ORIGINS` - Your domain(s)

### 4. SSL Certificates

```bash
# Install certbot
sudo apt install certbot

# Generate certificates
sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com

# Copy certificates
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem nginx/ssl/cert.pem
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem nginx/ssl/key.pem
```

### 5. Database Setup

```bash
# Start database only
docker-compose up -d db redis

# Run migrations
docker-compose exec api alembic upgrade head

# Seed initial data
docker-compose exec api python -m scripts.seed
```

### 6. Start All Services

```bash
make prod

# Or manually:
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### 7. Verify Deployment

```bash
# Check all services
docker-compose ps

# View logs
docker-compose logs -f

# Test health endpoint
curl https://yourdomain.com/health
```

## Monitoring

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api

# Nginx access logs
tail -f nginx/logs/access.log
```

### Celery Monitoring (Flower)

Access at: `http://your-server:5555`

## Backup

### Database Backup

```bash
docker-compose exec db pg_dump -U postgres multitenant_prod > backup_$(date +%Y%m%d).sql
```

### Restore Database

```bash
cat backup_YYYYMMDD.sql | docker-compose exec -T db psql -U postgres multitenant_prod
```

## Updates

```bash
cd /opt/multitenant-api
git pull origin main
docker-compose -f docker-compose.yml -f docker-compose.prod.yml pull
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
docker-compose exec api alembic upgrade head
```

## Troubleshooting

### Reset Everything

```bash
make down
make clean
# Reconfigure and restart
```

### Database Issues

```bash
# Access database
docker-compose exec db psql -U postgres multitenant_prod

# Check connections
docker-compose exec db psql -U postgres -c "SELECT * FROM pg_stat_activity;"
```

### Performance Issues

```bash
# Check resource usage
docker stats

# Scale workers
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d --scale celery_worker=4
```

## Security Checklist

- [ ] Changed all default passwords
- [ ] JWT_SECRET_KEY is random and secure
- [ ] SSL certificates installed and auto-renewing
- [ ] Firewall configured (ports 80, 443, 22 only)
- [ ] Database not exposed publicly
- [ ] Redis password protected
- [ ] Regular backups configured
- [ ] Monitoring and alerting setup
- [ ] Rate limiting enabled in Nginx
- [ ] CORS origins properly configured
