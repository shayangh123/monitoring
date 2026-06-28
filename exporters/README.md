# Exporters

This directory contains everything needed to install Prometheus exporters on your **target servers** (the servers you want to monitor).

Each exporter is a small service that exposes metrics on an HTTP port. Prometheus on the monitoring server scrapes those ports every 15 seconds.

---

## Quick Start

```bash
# 1. Copy this directory to the target server
scp -r exporters/ user@YOUR_SERVER_IP:/opt/exporters

# 2. SSH into the target server
ssh user@YOUR_SERVER_IP
cd /opt/exporters

# 3. Create your .env file
cp .env.example .env
nano .env   # fill in credentials

# 4. Start the exporters you need (see profiles below)
docker compose --profile common up -d
```

---

## Docker Compose Profiles

All exporters share a single `docker-compose.yml` and are enabled via **profiles**. Only the containers for the profiles you specify will start.

| Profile | Container | Port | Install when |
|---------|-----------|------|--------------|
| `common` | node_exporter | 9100 | Every Linux server |
| `docker` | cadvisor | 8080 | Server runs Docker containers |
| `postgres` | postgres_exporter | 9187 | Server runs PostgreSQL |
| `redis` | redis_exporter | 9121 | Server runs Redis |
| `nginx` | nginx_exporter | 9113 | Server runs Nginx (HTTP) |
| `nginx_ssl` | nginx_exporter_ssl | 9113 | Server runs Nginx (HTTPS) |
| `celery` | flower | 5555 | Server runs Celery workers |
| `elasticsearch` | elasticsearch_exporter | 9114 | Server runs Elasticsearch |
| `blackbox_exporter` | blackbox_exporter | 9115 | Monitoring server only |

**Examples:**

```bash
# Minimal — every server should have at least this
docker compose --profile common up -d

# Django app server (node + nginx + postgres + redis)
docker compose --profile common --profile nginx --profile postgres --profile redis up -d

# Celery worker server
docker compose --profile common --profile celery up -d

# Monitoring server (blackbox probe runner)
docker compose --profile blackbox_exporter up -d
```

---

## Exporter Setup Notes

### Node Exporter

No configuration needed. Exposes host-level metrics: CPU, memory, disk, network.

```bash
docker compose --profile common up -d
curl http://localhost:9100/metrics | grep node_cpu
```

---

### PostgreSQL Exporter

Set `POSTGRES_DSN` in your `.env`:

```
POSTGRES_DSN=postgresql://prometheus:password@127.0.0.1:5432/mydb?sslmode=disable
```

Create a dedicated read-only user in PostgreSQL:

```sql
CREATE USER prometheus WITH PASSWORD 'your_password';
GRANT pg_monitor TO prometheus;
```

```bash
docker compose --profile postgres up -d
curl http://localhost:9187/metrics | grep pg_up
```

---

### Redis Exporter

Set `REDIS_ADDR` in your `.env`:

```
# No password:
REDIS_ADDR=127.0.0.1:6379

# With password:
REDIS_ADDR=redis://:your_password@127.0.0.1:6379
```

```bash
docker compose --profile redis up -d
curl http://localhost:9121/metrics | grep redis_up
```

---

### Nginx Exporter

Nginx must expose a `stub_status` page before the exporter can scrape it.
See `nginx/nginx-status.conf` for the config snippet to add to your Nginx server blocks.

```bash
# After adding stub_status to Nginx and reloading:
sudo nginx -t && sudo systemctl reload nginx

docker compose --profile nginx up -d
curl http://localhost:9113/metrics | grep nginx_up
```

Use `nginx_ssl` instead of `nginx` if your Nginx uses HTTPS.

---

### Celery / Flower

Set `CELERY_BROKER_URL` in your `.env`:

```
CELERY_BROKER_URL=redis://:your_password@127.0.0.1:6379/0
```

```bash
docker compose --profile celery up -d
# Flower UI available at http://localhost:5555
curl http://localhost:5555/api/workers
```

---

### MinIO

MinIO has a **built-in** metrics endpoint — no extra container needed.
See `minio/README.md` for setup instructions.

---

### Django / DRF

Expose a `/metrics` endpoint directly from your Django app.
See `django/setup.md` for the full setup.

---

### Blackbox Exporter

Runs on the **monitoring server**, not on target servers. It performs HTTP/TCP probes from the outside to check if your endpoints are reachable.

Place `blackbox/blackbox.yml` on the monitoring server at `/etc/monitoring/blackbox/blackbox.yml`, then:

```bash
docker compose --profile blackbox_exporter up -d

# Test a probe manually:
curl "http://localhost:9115/probe?target=https://example.com&module=http_2xx"
```

---

## After Installation

Once exporters are running, register the server in Prometheus by adding its IP to the appropriate target file in `prometheus/config/targets/`. Prometheus will pick up the change automatically — no restart needed.
