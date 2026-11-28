# Phase 11 — Production Operations, Security & Deployment Guide

## 1. System Architecture Overview
**Personal Cyber Academy** is a modular monolith composed of:
- **Reverse Proxy (`reverse_proxy` — Nginx 1.27)**: Terminates HTTP/HTTPS and routes `/api/v1/ws/vms/*/terminal` to `ssh_gateway:8022`, `/api/` to `backend:8000`, and `/` to `frontend:3000`.
- **FastAPI Backend (`backend:8000`)**: Auth/RBAC, Education, Roadmaps, Lab Builder, Advanced Labs, Monetization, and ticket issuance. Does **not** mount `/var/run/docker.sock` and does **not** hold SSH private keys or Proxmox tokens.
- **Celery Workers & Beat (`celery_worker`, `celery_beat`)**: General background jobs and scheduled subscription expiration (`monetization.expire_subscriptions` every 300s).
- **Isolated Docker Lab Worker (`docker_lab_worker`)**: Dedicated queue `docker_labs`; only service with `/var/run/docker.sock`.
- **Isolated VM Worker (`vm_worker`)**: Dedicated queue `vm_labs`; only service holding Proxmox API credentials.
- **Isolated SSH Gateway (`ssh_gateway:8022`)**: Dedicated WebSocket-to-SSH bridge; only service holding `/run/secrets/vm_ssh_key:ro`.
- **PostgreSQL 16 & Redis 7**: Internal data network (`pca_data_net`, `internal: true` in `docker-compose.prod.yml`).

## 2. Production Deployment Guide
Prerequisites: Docker Engine 24+, Docker Compose v2, TLS termination (or upstream load balancer), and populated `.env.prod`.
```bash
# 1. Validate production compose configuration
docker compose -f docker-compose.prod.yml --env-file .env.prod config -q

# 2. Start PostgreSQL & Redis first and run migrations
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d postgres redis
docker compose -f docker-compose.prod.yml --env-file .env.prod run --rm backend alembic upgrade head

# 3. Start full stack
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

## 3. Environment Variable Reference (Required in Production)
- `APP_ENV=production` (enables JSON logging, disables `/docs` & `/redoc`, enforces strict origin checks)
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DATABASE_URL`
- `REDIS_PASSWORD`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
- `JWT_SECRET_KEY`, `FLAG_HMAC_SECRET`
- `DOCKER_WORKER_SECRET`, `VM_WORKER_SECRET`
- `FRONTEND_URL`, `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_WS_URL`
- `REQUIRE_SUBSCRIPTION_FOR_ADVANCED_LABS=true`
- `ALLOWED_VM_SUBNETS` (e.g., `10.200.0.0/16,10.201.0.0/16`)

## 4. Database Migrations, Backup & Restore (PITR)
- **Migrations**: `cd backend && alembic upgrade head` (current head: `0013_monetization_audit`).
- **Rollback limitation**: Financial audit logs and dropped constraints require careful verification before `alembic downgrade`; always take a `pg_dump` before migrating.
- **Automated Backups**: Schedule `infrastructure/deployment/backup-postgres.sh` via cron (e.g., daily at 02:00 UTC, 14-day retention).
- **Restore**: Use `infrastructure/deployment/restore-postgres.sh <backup.sql.gz> <target_db>`.
- **Point-in-Time Recovery (PITR)**: Enable PostgreSQL `wal_level = replica`, `archive_mode = on`, and ship WAL segments to encrypted object storage (S3/MinIO) for sub-day RPO.
- **Redis Persistence**: `infrastructure/docker/redis/redis.prod.conf` enables `appendonly yes`, `appendfsync everysec`, RDB snapshots, and `maxmemory-policy noeviction`.

## 5. Security Operations & Defense-in-Depth
- **Secret Redaction**: `backend/app/core/logging.py` strips Bearer/Basic tokens, passwords, private keys, payment secrets, and CTF flags from all logs.
- **Correlation IDs**: Every HTTP request receives/propagates `X-Request-ID` in logs and response headers.
- **Container Hardening**: `cap_drop: [ALL]`, `no-new-privileges: true`, `read_only: true` with `/tmp` tmpfs on stateless services. Container escape cannot be declared impossible; defense-in-depth combines non-root execution, capability dropping, isolated bridge networks, and resource limits.

## 6. Monitoring & Incident Response
- **Health Endpoints**: `GET /healthz` (API + DB + Redis), `GET /api/v1/health` (detailed dependency status), `GET :8022/healthz` (SSH Gateway).
- **Key Alerts**: 5xx rate, `/healthz` 503, Celery queue depth (`docker_labs`, `vm_labs`), `payment_webhook_events` with `signature_valid=false`, and `monetization.expire_subscriptions` failures.
- **Incident Response**: Rotate compromised `JWT_SECRET_KEY` / `FLAG_HMAC_SECRET` (using `FLAG_HMAC_PREVIOUS_SECRET` for zero-downtime flag rotation), revoke active sessions, inspect `financial_audit_logs` and `payment_webhook_events`.

## 7. Payment Production Gate (Payme & Click — `NOT VERIFIED` Live)
- Keep `PAYME_SANDBOX=true` and `CLICK_SANDBOX=true` until merchant credentials are configured.
- **Payme**: Configure Merchant ID + Secret Key, register HTTPS JSON-RPC 2.0 callback URL `https://<domain>/api/v1/monetization/webhooks/payme`, and test `CheckPerformTransaction`, `CreateTransaction`, `PerformTransaction`, `CancelTransaction` in Payme Sandbox.
- **Click**: Configure Service ID + Merchant ID + Secret Key, register Prepare/Complete HTTPS URL `https://<domain>/api/v1/monetization/webhooks/click`, and test `action=0` / `action=1` in Click Sandbox.
- **Recurring Billing Limitation**: Automatic card tokenization/rebilling is not enabled; users renew via checkout. Outbound provider refund APIs are `NOT VERIFIED`.

## 8. VM Infrastructure Production Gate (`NOT VERIFIED` Real Hypervisor)
- Proxmox/KVM real provisioning is **not verified** without a connected hypervisor.
- Production requirements: dedicated least-privilege Proxmox API token (`vm_worker` only), isolated VLAN/bridge (`10.200.0.0/16`) with egress firewall blocking LAN/metadata IPs, QEMU guest agent enabled on templates, and SSH public key injected into templates matching `ssh_gateway`'s read-only `/run/secrets/vm_ssh_key`.
