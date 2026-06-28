# Production Monitoring Stack

A complete, self-hosted observability solution built with **Prometheus**, **Grafana**, and a custom **FastAPI alert webhook**. Designed to monitor Django/DRF applications and their infrastructure (PostgreSQL, Redis, Nginx, Celery, MinIO) across production servers, with real-time notifications via Bale messenger and SMS.

---

## Table of Contents

1. [Architecture](#architecture)
2. [Repository Structure](#repository-structure)
3. [Prerequisites](#prerequisites)
4. [Step 1 — Install Exporters on Target Servers](#step-1--install-exporters-on-target-servers)
   - [Node Exporter (Linux host metrics)](#node-exporter-linux-host-metrics)
   - [PostgreSQL Exporter](#postgresql-exporter)
   - [Redis Exporter](#redis-exporter)
   - [Nginx Exporter](#nginx-exporter)
   - [Celery / Flower](#celery--flower)
   - [MinIO (built-in metrics)](#minio-built-in-metrics)
   - [Django / DRF (django-prometheus)](#django--drf-django-prometheus)
   - [Blackbox Exporter (HTTP probing)](#blackbox-exporter-http-probing)
5. [Step 2 — Deploy Prometheus](#step-2--deploy-prometheus)
   - [Start Prometheus](#start-prometheus)
   - [Add a New Target](#add-a-new-target)
   - [Reload Config Without Restart](#reload-config-without-restart)
6. [Step 3 — Configure Grafana](#step-3--configure-grafana)
   - [Add Prometheus Data Source](#add-prometheus-data-source)
   - [Import Dashboards](#import-dashboards)
   - [Build a Panel From Scratch](#build-a-panel-from-scratch)
7. [Step 4 — Configure Alert Rules in Grafana](#step-4--configure-alert-rules-in-grafana)
   - [How Grafana Alerting Works](#how-grafana-alerting-works)
   - [Import Alert Rules](#import-alert-rules)
   - [Create an Alert Rule Manually](#create-an-alert-rule-manually)
8. [Step 5 — Deploy the Alert Webhook](#step-5--deploy-the-alert-webhook)
   - [How the Webhook Works](#how-the-webhook-works)
   - [Setup and Run](#setup-and-run)
   - [Add a New Notification Channel](#add-a-new-notification-channel)
9. [Step 6 — Wire Grafana Alerts to the Webhook](#step-6--wire-grafana-alerts-to-the-webhook)
10. [Tech Stack](#tech-stack)

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        TARGET SERVERS                           │
│                                                                 │
│  ┌─────────────┐  ┌──────────────────┐  ┌──────────────────┐  │
│  │node_exporter│  │postgres_exporter │  │  redis_exporter  │  │
│  │  :9100      │  │     :9187        │  │     :9121        │  │
│  └──────┬──────┘  └────────┬─────────┘  └────────┬─────────┘  │
│         │                  │                      │            │
│  ┌──────┴──────┐  ┌────────┴─────────┐  ┌────────┴─────────┐  │
│  │nginx_export │  │  Flower (Celery) │  │  MinIO :9000     │  │
│  │  :9113      │  │     :5555        │  │  (built-in)      │  │
│  └──────┬──────┘  └────────┬─────────┘  └────────┬─────────┘  │
│         │                  │                      │            │
│  ┌──────┴──────────────────┴──────────────────────┴─────────┐  │
│  │       Django /metrics endpoint  :8000/metrics            │  │
│  └──────────────────────────────────────────────────────────┘  │
└────────────────────────────┬────────────────────────────────────┘
                             │  scrape (pull)
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      MONITORING SERVER                          │
│                                                                 │
│  ┌─────────────────────┐      ┌──────────────────────────────┐ │
│  │     Prometheus       │◄────►│    blackbox_exporter :9115   │ │
│  │       :9090          │      │  (HTTP endpoint probing)     │ │
│  └──────────┬──────────┘      └──────────────────────────────┘ │
│             │                                                   │
│             ▼                                                   │
│  ┌─────────────────────┐                                        │
│  │       Grafana        │                                       │
│  │       :3000          │                                       │
│  │                      │                                       │
│  │  Dashboards          │                                       │
│  │  Alert Rules ────────┼──► Alert Webhook (FastAPI) :8000     │
│  └─────────────────────┘          │                            │
│                                   │                            │
└───────────────────────────────────┼────────────────────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
               Bale Bot         Kavenegar       Telegram
             (all alerts)     (SMS — server/   (optional)
                               DRF alerts only)
```

**Scrape flow:** Prometheus pulls metrics from all exporters every 15 seconds. Grafana reads from Prometheus and evaluates alert rules. When a rule fires, Grafana POSTs a webhook payload to the FastAPI service, which formats the message and delivers it to Bale messenger and/or SMS.

---

## Repository Structure

```
monitoring-stack/
│
├── exporters/                    # Step 1 — runs on each target server
│   ├── docker-compose.yml        # All exporters, enabled via Docker profiles
│   ├── .env.example              # Credentials template
│   ├── blackbox/
│   │   └── blackbox.yml          # Blackbox exporter probe modules
│   ├── django/
│   │   └── setup.md              # How to expose /metrics in Django
│   ├── minio/
│   │   └── setup.md              # How to enable MinIO built-in metrics
│   └── nginx/
│       └── nginx-status.conf     # Nginx stub_status snippet
│
├── prometheus/                   # Step 2 — runs on monitoring server
│   ├── docker-compose.yml
│   └── config/
│       ├── prometheus.yml        # Global scrape config
│       └── targets/              # Per-service target files (file_sd)
│           ├── node.yml
│           ├── postgres.yml
│           ├── redis.yml
│           ├── nginx.yml
│           ├── celery.yml
│           ├── minio.yml
│           ├── django.yml
│           └── blackbox.yml
│
├── grafana/                      # Steps 3 & 4 — Grafana configuration
│   └── alert_rules/
│       └── rules.yaml            # Exportable Grafana alert rules
│
└── alert_webhook/                # Step 5 — notification service
    ├── main.py                   # FastAPI app: receives webhooks, sends notifications
    ├── Dockerfile
    ├── docker-compose.yml
    ├── requirements.txt
    └── .env.example
```

---

## Prerequisites

| Component | Where | Notes |
|-----------|-------|-------|
| Docker + Docker Compose | Every server | v2.x (compose plugin) |
| Grafana | Monitoring server | Can run as Docker container |
| Prometheus | Monitoring server | Deployed via `prometheus/docker-compose.yml` |
| Bale bot token | — | Create via [@BotFather](https://ble.ir) on Bale |
| Kavenegar account | — | For SMS alerts; optional |

---

## Step 1 — Install Exporters on Target Servers

All exporters are in `exporters/docker-compose.yml` and use **Docker Compose profiles** so you only start the ones you need on each server.

### Copy files to the target server

```bash
scp -r exporters/ user@YOUR_SERVER_IP:/opt/exporters
ssh user@YOUR_SERVER_IP
cd /opt/exporters
cp .env.example .env
nano .env        # fill in your credentials
```

### Start exporters by profile

```bash
# Always install node_exporter on every server:
docker compose --profile common up -d

# Add more profiles as needed:
docker compose --profile common --profile postgres --profile redis up -d
docker compose --profile common --profile nginx up -d
docker compose --profile common --profile celery up -d
```

Available profiles:

| Profile | Service | Port | Use when |
|---------|---------|------|----------|
| `common` | node_exporter, cadvisor | 9100, 8080 | Every Linux server |
| `postgres` | postgres_exporter | 9187 | Server runs PostgreSQL |
| `redis` | redis_exporter | 9121 | Server runs Redis |
| `nginx` | nginx_exporter | 9113 | Server runs Nginx (HTTP) |
| `nginx_ssl` | nginx_exporter_ssl | 9113 | Server runs Nginx (HTTPS) |
| `celery` | Flower | 5555 | Server runs Celery workers |
| `elasticsearch` | elasticsearch_exporter | 9114 | Server runs Elasticsearch |
| `blackbox_exporter` | blackbox_exporter | 9115 | Monitoring server only |

---

### Node Exporter (Linux host metrics)

Exposes CPU, memory, disk, network metrics.

```bash
docker compose --profile common up -d
# Verify: curl http://localhost:9100/metrics
```

---

### PostgreSQL Exporter

Requires a DSN in `.env`:

```
POSTGRES_DSN=postgresql://user:password@127.0.0.1:5432/mydb?sslmode=disable
```

The PostgreSQL user needs the following grants:

```sql
CREATE USER prometheus WITH PASSWORD 'your_password';
GRANT pg_monitor TO prometheus;
```

```bash
docker compose --profile postgres up -d
# Verify: curl http://localhost:9187/metrics | grep pg_up
```

---

### Redis Exporter

Set in `.env`:

```
REDIS_ADDR=127.0.0.1:6379
```

If Redis has a password: `REDIS_ADDR=redis://:your_password@127.0.0.1:6379`

```bash
docker compose --profile redis up -d
# Verify: curl http://localhost:9121/metrics | grep redis_up
```

---

### Nginx Exporter

Nginx must expose the `stub_status` page. Add the snippet from `exporters/nginx/nginx-status.conf` to your Nginx server block:

```nginx
# /etc/nginx/snippets/nginx-status.conf
location /nginx_status {
    stub_status;
    allow 172.17.0.0/16;   # Docker bridge network
    allow 127.0.0.1;
    deny all;
}
```

Include it in every server block that should expose metrics:

```nginx
server {
    listen 80;
    server_name example.com;

    include /etc/nginx/snippets/nginx-status.conf;

    location / {
        proxy_pass http://app;
    }
}
```

```bash
sudo nginx -t && sudo systemctl reload nginx
docker compose --profile nginx up -d
# Verify: curl http://localhost:9113/metrics | grep nginx_up
```

For HTTPS use the `nginx_ssl` profile instead.

---

### Celery / Flower

Flower is a web UI + metrics API for Celery workers. Set in `.env`:

```
CELERY_BROKER_URL=redis://:your_password@127.0.0.1:6379/0
```

```bash
docker compose --profile celery up -d
# Verify: curl http://localhost:5555/api/workers
```

---

### MinIO (built-in metrics)

MinIO ships with a Prometheus metrics endpoint — no extra container needed. Enable it:

```bash
sudo nano /etc/systemd/system/minio.service
# Add this line under [Service]:
Environment="MINIO_PROMETHEUS_AUTH_TYPE=public"

sudo systemctl daemon-reload
sudo systemctl restart minio
# Verify: curl http://localhost:9000/minio/v2/metrics/cluster
```

---

### Django / DRF (django-prometheus)

See `exporters/django/setup.md` for the full walkthrough. Quick summary:

**1. Install:**
```bash
pip install django-prometheus
```

**2. `settings.py`:**
```python
INSTALLED_APPS = [
    "django_prometheus",
    # ... your apps
]

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    # ... your middleware
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]
```

**3. `urls.py`:**
```python
from django.urls import path, include

urlpatterns = [
    path("", include("django_prometheus.urls")),
    # ... your routes
]
```

**Verify:** `curl http://your-server:8000/metrics`

---

### Blackbox Exporter (HTTP probing)

The blackbox exporter performs synthetic HTTP/TCP/ICMP probes from the monitoring server. It's what lets Prometheus check whether your HTTPS endpoints respond with 2xx.

Deploy it on the **monitoring server** (not on target servers):

```bash
docker compose --profile blackbox_exporter up -d
# Verify: curl "http://localhost:9115/probe?target=https://example.com&module=http_2xx"
```

Probe modules are defined in `exporters/blackbox/blackbox.yml`:

```yaml
modules:
  http_2xx:         # checks HTTP 200 response
    prober: http
    timeout: 5s
    http:
      preferred_ip_protocol: ip4

  tcp_connect:      # checks TCP port is open
    prober: tcp
    timeout: 5s

  ping:             # ICMP ping
    prober: icmp
    timeout: 5s
```

---

## Step 2 — Deploy Prometheus

Prometheus runs on your dedicated monitoring server and scrapes all target exporters on a 15-second interval.

### Start Prometheus

```bash
git clone https://github.com/YOUR_USERNAME/monitoring-stack.git
cd monitoring-stack/prometheus

# Edit targets with your actual server IPs (see config/targets/*.yml)
# Then start:
docker compose up -d

# Verify: open http://YOUR_MONITORING_SERVER:9090
```

### Target files

Each file in `prometheus/config/targets/` registers one service type. Example `node.yml`:

```yaml
- targets:
    - "192.168.1.10:9100"   # web-server-01
    - "192.168.1.11:9100"   # db-server-01

  labels:
    env: production
```

You can add as many targets per file as you have servers. Labels added here appear on every metric scraped from that target.

### Add a new target

1. Edit or create the relevant file in `prometheus/config/targets/`. For example, to add a second server to node monitoring:

```yaml
# prometheus/config/targets/node.yml
- targets:
    - "192.168.1.10:9100"
    - "192.168.1.20:9100"   # ← add this line

  labels:
    env: production
```

2. Because Prometheus uses `file_sd_configs`, it watches the target files for changes and **reloads automatically** — no restart needed.

### Reload config without restart

If you change `prometheus.yml` itself (not just target files):

```bash
curl -X POST http://localhost:9090/-/reload
```

> The `--web.enable-lifecycle` flag in `docker-compose.yml` enables this endpoint.

### Verify targets are up

Open `http://YOUR_MONITORING_SERVER:9090/targets` — all targets should show `UP` state with the last scrape time.

---

## Step 3 — Configure Grafana

### Add Prometheus Data Source

1. Open Grafana → **Connections → Data sources → Add data source**
2. Select **Prometheus**
3. Set URL to `http://prometheus:9090` (if Grafana and Prometheus are on the same Docker network) or `http://YOUR_MONITORING_SERVER:9090`
4. Click **Save & test** — you should see "Data source is working"

### Import Dashboards

The fastest way to get started is importing community dashboards from [grafana.com/grafana/dashboards](https://grafana.com/grafana/dashboards):

| Dashboard | ID | Covers |
|-----------|----|--------|
| Node Exporter Full | `1860` | CPU, memory, disk, network |
| PostgreSQL | `9628` | Queries, connections, cache |
| Redis | `763` | Memory, ops/sec, keys |
| Nginx | `9614` | Requests, connections, errors |
| Blackbox Exporter | `7587` | HTTP probe results |
| Django (django-prometheus) | `17658` | Request latency, error rates |

**To import:**
1. Grafana → **Dashboards → Import**
2. Enter the dashboard ID → **Load**
3. Select your Prometheus data source → **Import**

### Build a Panel From Scratch

1. **Create a dashboard:** Dashboards → New → New dashboard
2. **Add panel:** click **Add visualization**
3. **Select data source:** Prometheus
4. **Write a PromQL query** in the query editor, for example:

```promql
# CPU usage % per server
100 - (avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100)

# Memory available
node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes * 100

# HTTP request rate on Django
rate(django_http_requests_total_by_method_total[5m])

# Redis memory usage
redis_memory_used_bytes

# Postgres active connections
pg_stat_activity_count{state="active"}
```

5. Set **Panel title**, choose visualization type (Time series, Gauge, Stat, etc.)
6. Click **Apply** → **Save dashboard**

**Useful PromQL patterns:**

```promql
# Is a service up? (1 = up, 0 = down)
up{job="node"}
nginx_up{job="nginx"}
redis_up{job="redis"}
pg_up{job="postgres"}

# Disk usage %
(node_filesystem_size_bytes - node_filesystem_free_bytes)
  / node_filesystem_size_bytes * 100

# Network traffic in/out
rate(node_network_receive_bytes_total[5m])
rate(node_network_transmit_bytes_total[5m])

# Celery task queue length (via Flower)
flower_events_total
```

---

## Step 4 — Configure Alert Rules in Grafana

### How Grafana Alerting Works

```
Alert Rule
  │
  ├── Query: runs a PromQL expression on an interval (e.g. every 1m)
  ├── Condition: e.g. "result == 0" or "result > threshold"
  ├── Pending period: how long condition must be true before firing
  │
  └── When fires → Notification Policy → Contact Point → Webhook / Email / etc.
```

- **Firing:** condition is currently true
- **Pending:** condition became true but pending period not elapsed yet
- **Resolved:** condition returned to normal
- **No data:** query returned no data (often means the exporter is down)

### Import Alert Rules

The file `grafana/alert_rules/rules.yaml` contains all pre-built rules, exported from Grafana.

**To import:**
1. Grafana → **Alerting → Alert rules**
2. Click the ⋮ menu → **Import**
3. Upload `grafana/alert_rules/rules.yaml`

This imports rules for: Server down, Nginx down, Redis down, PostgreSQL down, Django/DRF down, MinIO down.

**To export your own rules** (after making changes in Grafana):
1. Grafana → **Alerting → Alert rules**
2. Click **Export all** → save as `grafana/alert_rules/rules.yaml`

### Create an Alert Rule Manually

1. Grafana → **Alerting → Alert rules → New alert rule**

2. **Define query and condition:**
   - Data source: Prometheus
   - Query A: `up{job="node"}` → set to Instant query
   - Query C (Expression): `$A == 0` → type: Threshold, condition: is equal to 0

3. **Set evaluation behavior:**
   - Evaluation group: choose or create (e.g. `infrastructure`, 1m interval)
   - Pending period: `1m` (fires only after being down for 1 minute, avoids flapping)

4. **Add annotations** (appear in notifications):
   - Summary: `🔴 Server is DOWN: {{ $labels.server }}`
   - Description: `Job: {{ $labels.job }} | Instance: {{ $labels.instance }} is unreachable`

5. **Notification settings:**
   - Contact point: `webhook` (see Step 6)
   - Group interval: `1m`
   - Repeat interval: `5m` (re-notify every 5 min while still firing)

6. **Save rule**

### Alert Rules Reference

| Rule | PromQL | Meaning |
|------|--------|---------|
| Server down | `up{job="node"} == 0` | node_exporter unreachable |
| Nginx down | `nginx_up{job="nginx"} == 0` | Nginx process stopped |
| Redis down | `redis_up{job="redis"} == 0` | Redis unreachable |
| PostgreSQL down | `pg_up{job="postgres"} == 0` | Postgres unreachable |
| Django/DRF down | `up{job="django"} == 0` | App not serving /metrics |
| MinIO down | `up{job="minio"} == 0` | MinIO not responding |

---

## Step 5 — Deploy the Alert Webhook

### How the Webhook Works

```
Grafana fires alert
       │
       │  POST /webhook  (JSON payload)
       ▼
  FastAPI app (main.py)
       │
       ├── Log the alert (title, state, per-alert labels)
       │
       ├── send_bale()              ← always: every alert → Bale messenger
       │      └── build_text()     formats Persian-language message
       │                           with Jalali (Solar Hijri) timestamp
       │
       └── send_sms_kavenegar()    ← only for "server" or "DRF" alerts
              └── build_text()     same message → Kavenegar SMS gateway
```

The filter `SMS_ALERT_KEYWORDS = ["server", "DRF"]` in `main.py` means SMS is only sent for critical infrastructure and API alerts — not every minor alert. You can adjust this list freely.

### Setup and Run

```bash
cd alert_webhook
cp .env.example .env
nano .env    # fill in your tokens
docker compose up -d

# Verify the service is healthy:
curl http://localhost:8000/health
# → {"status": "ok"}

# Test a webhook manually:
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Alert",
    "state": "firing",
    "alerts": [{
      "status": "firing",
      "labels": {"alertname": "server", "instance": "192.168.1.10:9100", "severity": "critical"},
      "annotations": {"summary": "Server is DOWN", "description": "Node exporter unreachable"}
    }]
  }'
```

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BALE_TOKEN` | Yes | Bale bot token from BotFather |
| `BALE_CHAT` | Yes | Target chat/group ID |
| `KAVENEGAR_API` | Yes | Kavenegar API key |
| `KAVENEGAR_FROM` | Yes | Registered sender number |
| `KAVENEGAR_TO` | Yes | Comma-separated recipient numbers |
| `TELEGRAM_TOKEN` | Optional | Telegram bot token (uncomment in main.py) |
| `TELEGRAM_CHAT` | Optional | Telegram chat ID |
| `SMTP_HOST` | Optional | SMTP server (uncomment email section) |

### Add a New Notification Channel

The webhook is designed to be extended. To add **Telegram**:

1. Uncomment the Telegram block in `main.py`
2. Add `TELEGRAM_TOKEN` and `TELEGRAM_CHAT` to `.env`
3. Call `send_telegram(payload)` inside `handle_alert()`

To add **Email**, uncomment the SMTP block and call `send_email(payload)`.

### Notification Message Format

Messages are formatted in Persian with emoji status indicators and include a Jalali timestamp:

```
🔴 خطایی رخ داده است
عنوان    : Server Down Alert
──────────────────────────────
نام هشدار : server
سرویس     : 192.168.1.10:9100
شدت       : بحرانی 🚨
خلاصه     : Server is DOWN

🕐 1403/04/07 - 14:23
```

---

## Step 6 — Wire Grafana Alerts to the Webhook

### 1. Create a Contact Point

1. Grafana → **Alerting → Contact points → Add contact point**
2. Name: `webhook`
3. Integration: **Webhook**
4. URL: `http://YOUR_MONITORING_SERVER:8000/webhook`
5. **Save contact point**

### 2. Set the Notification Policy

1. Grafana → **Alerting → Notification policies**
2. Edit the **Default policy** (or create a nested policy)
3. Set **Default contact point** → `webhook`
4. Optionally set:
   - Group wait: `30s` (wait before sending first notification in a group)
   - Group interval: `1m` (wait before sending new notifications for an ongoing group)
   - Repeat interval: `5m` (repeat notification while alert is still firing)

### 3. Test End-to-End

1. Temporarily change a rule's condition to something always true (e.g. `up{job="node"} > 0` becomes `== 0`)
2. Wait for the evaluation interval → alert should move to **Pending** then **Firing**
3. Check your Bale channel for the notification
4. Revert the rule

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Metrics collection | Prometheus | Scrapes all exporters |
| Visualization | Grafana | Dashboards and alerting engine |
| Host metrics | node_exporter | CPU, memory, disk, network |
| Database metrics | postgres_exporter | PostgreSQL stats |
| Cache metrics | redis_exporter | Redis stats |
| Web server metrics | nginx_exporter | Nginx connection/request stats |
| Task queue | Flower | Celery worker metrics |
| Object storage | MinIO built-in | MinIO cluster metrics |
| App metrics | django-prometheus | Django request/response stats |
| Endpoint probing | blackbox_exporter | HTTP/TCP synthetic monitoring |
| Alert delivery | FastAPI + httpx | Webhook receiver |
| Messenger | Bale Bot API | In-app push notifications |
| SMS | Kavenegar | SMS alerts for critical events |
| Persian date | jdatetime | Jalali timestamps in messages |
| Containerization | Docker Compose | All services run in containers |
