# Aura — Deployment Guide

## Overview

Aura uses Docker for all deployments. The same images run in development, staging, and production — only environment variables and resource limits differ.

---

## Production Checklist

Before deploying to production:

- [ ] Set a strong, unique `JWT_SECRET_KEY` (min 32 chars, generated with `openssl rand -hex 32`)
- [ ] Set strong `POSTGRES_PASSWORD`
- [ ] Configure `SMTP_*` variables for email
- [ ] Set `ENVIRONMENT=production`
- [ ] Set `DEBUG=false`
- [ ] Set `BACKEND_CORS_ORIGINS` to your actual frontend URL
- [ ] Set `NEXT_PUBLIC_API_URL` to your actual API URL
- [ ] Configure SSL/TLS termination (Nginx, Cloudflare, load balancer)
- [ ] Set up database backups (see [Database Backups](#database-backups))
- [ ] Configure monitoring (see [Monitoring](#monitoring))
- [ ] Test health endpoints: `GET /api/v1/health`
- [ ] Run smoke tests against staging before promoting to production

---

## Docker Deployment

### 1. Build Images

```bash
# Build both images
docker compose build

# Build specific image
docker compose build api
docker compose build web
```

### 2. Configure Production Environment

```bash
cp .env.example .env
# Edit .env with production values — never commit this file
$EDITOR .env
```

Critical production values:

```bash
ENVIRONMENT=production
DEBUG=false
JWT_SECRET_KEY=$(openssl rand -hex 32)
POSTGRES_PASSWORD=$(openssl rand -hex 16)
BACKEND_CORS_ORIGINS=["https://yourdomain.com"]
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
NEXT_PUBLIC_APP_URL=https://yourdomain.com
```

### 3. Start Services

```bash
# Start all services
docker compose up -d

# Verify services are healthy
docker compose ps
```

### 4. Run Migrations

```bash
docker compose exec api alembic upgrade head
```

### 5. Verify Deployment

```bash
# Check API health
curl https://api.yourdomain.com/api/v1/health

# Check readiness
curl https://api.yourdomain.com/api/v1/health/ready

# View logs
docker compose logs -f api
```

---

## Environment Promotion

```
development → staging → production
```

### Staging

- Uses same Docker Compose setup as production
- Different database (separate Postgres instance or schema)
- Run full test suite before deploying
- Accessible to internal team only

### Production

- Deploy from `main` branch only
- Use semantic versioning tags (`v1.2.3`)
- Require passing staging deployment
- Use rolling updates or blue-green to minimize downtime

---

## Database Setup

### Initial Setup

```bash
# Create database (if not using Docker Compose)
createdb aura_production

# Connect and create extensions
psql aura_production -c "CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\";"
psql aura_production -c "CREATE EXTENSION IF NOT EXISTS \"pgcrypto\";"
psql aura_production -c "CREATE EXTENSION IF NOT EXISTS \"pg_trgm\";"
```

### Running Migrations

```bash
# In Docker
docker compose exec api alembic upgrade head

# Direct (with connection string)
DATABASE_URL=postgresql+asyncpg://... alembic upgrade head

# Check current revision
docker compose exec api alembic current

# Verify migration history
docker compose exec api alembic history
```

### Rollback

```bash
# Roll back one migration
docker compose exec api alembic downgrade -1

# Roll back to specific revision
docker compose exec api alembic downgrade <revision_id>
```

---

## Database Backups

### Manual Backup

```bash
./infrastructure/scripts/backup-db.sh
```

This creates a compressed backup at `./backups/aura_YYYY-MM-DD_HH-MM-SS.sql.gz`.

### Automated Backups

Set up a cron job:

```cron
# Run daily backup at 2 AM
0 2 * * * /path/to/aura/infrastructure/scripts/backup-db.sh >> /var/log/aura-backup.log 2>&1
```

### Restore from Backup

```bash
# Decompress
gunzip backups/aura_2024-01-15_02-00-00.sql.gz

# Restore
docker compose exec -T postgres psql -U aura aura_db < backups/aura_2024-01-15_02-00-00.sql
```

---

## SSL/TLS

Aura does not handle SSL termination — that belongs in front of it:

### Option 1: Nginx with Let's Encrypt (self-hosted)

```bash
# Install certbot
apt-get install certbot python3-certbot-nginx

# Obtain certificate
certbot --nginx -d yourdomain.com -d api.yourdomain.com

# Auto-renew
echo "0 12 * * * /usr/bin/certbot renew --quiet" | crontab
```

### Option 2: Cloudflare (recommended for most teams)

- Enable Cloudflare proxying for your domain
- Set SSL/TLS mode to "Full (strict)"
- Use Cloudflare origin certificates

### Option 3: Cloud Load Balancer

AWS ALB, GCP HTTPS Load Balancer, or similar — configure SSL termination at the load balancer.

---

## Scaling

### Horizontal Scaling (API)

The FastAPI app is stateless — scale by increasing replica count:

```yaml
# docker-compose.prod.yml
services:
  api:
    deploy:
      replicas: 3
```

Or with Kubernetes:

```yaml
apiVersion: apps/v1
kind: Deployment
spec:
  replicas: 3
```

### Scaling Workers

```bash
# Increase Celery concurrency
CELERY_WORKER_CONCURRENCY=8 docker compose up -d celery-worker
```

### Database Scaling

- **Read scaling**: Add read replicas, use `DATABASE_READ_URL` for read-only queries
- **Connection pooling**: Use PgBouncer in front of PostgreSQL (recommended at 1000+ users)
- **Vertical scaling**: Increase Postgres memory/CPU as first step

---

## Monitoring

### Health Endpoints

| Endpoint | Purpose |
|----------|---------|
| `GET /api/v1/health` | Full health check (DB + Redis) |
| `GET /api/v1/health/live` | Liveness probe (process running) |
| `GET /api/v1/health/ready` | Readiness probe (DB + Redis connected) |

Configure your load balancer to use `/api/v1/health/ready` as the health check.

### Logging

All API logs are structured JSON in production. Configure your log aggregator (Datadog, Loggly, CloudWatch) to ingest Docker container logs.

```bash
# View logs
docker compose logs api --since 1h

# Pipe to JSON parser
docker compose logs api 2>&1 | jq -r '.message'
```

### Future: Sentry Integration

Set `SENTRY_DSN` in production `.env` and uncomment the Sentry initialization in `main.py`.

---

## Rollback Procedure

### Application Rollback

```bash
# Roll back to previous image tag
docker compose stop api web
docker pull ghcr.io/your-org/aura-api:previous-tag
docker pull ghcr.io/your-org/aura-web:previous-tag

# Update compose file with previous tags
# Then restart
docker compose up -d api web
```

### Database Rollback

```bash
# Roll back one migration
docker compose exec api alembic downgrade -1

# Restart application
docker compose restart api
```

⚠️ **Always back up the database before running migrations** in production.

---

## Security Hardening

### Application

- `JWT_SECRET_KEY`: min 32 chars, generated with `openssl rand -hex 32`
- Rate limiting is enabled by default — review `RATE_LIMIT_*` settings
- CORS is restricted to `BACKEND_CORS_ORIGINS`
- Security headers are set by the middleware

### Infrastructure

```bash
# Create dedicated user for running the app (not root)
adduser --system --group aura

# Restrict .env permissions
chmod 600 .env
chown aura:aura .env

# Run Docker with read-only filesystem where possible
docker compose run --read-only api ...
```

### Database

- Use a dedicated database user (not `postgres`)
- Grant minimum required permissions
- Enable `pg_audit` extension for audit logging in production

```sql
CREATE USER aura WITH PASSWORD 'strong_password';
GRANT CONNECT ON DATABASE aura_db TO aura;
GRANT USAGE ON SCHEMA public TO aura;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO aura;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO aura;
```
