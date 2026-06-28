# Prometheus

This directory contains the Prometheus server configuration. Prometheus runs on the **monitoring server** and scrapes metrics from all exporters on your target servers every 15 seconds.

---

## Directory Structure

```
prometheus/
├── docker-compose.yml       # Starts the Prometheus container
└── config/
    ├── prometheus.yml       # Global scrape configuration
    └── targets/             # Per-job target files (file_sd)
        ├── node.yml         # Linux host metrics (node_exporter :9100)
        ├── postgres.yml     # PostgreSQL (postgres_exporter :9187)
        ├── redis.yml        # Redis (redis_exporter :9121)
        ├── nginx.yml        # Nginx (nginx_exporter :9113)
        ├── celery.yml       # Celery (Flower :5555)
        ├── minio.yml        # MinIO (built-in :9000)
        ├── django.yml       # Django app (:8000/metrics)
        └── blackbox.yml     # HTTP endpoint probing
```

---

## Deploy

```bash
cd prometheus
docker compose up -d

# Verify Prometheus is running
curl http://localhost:9090/-/healthy
# → Prometheus Server is Healthy.

# Open the web UI
# http://YOUR_MONITORING_SERVER:9090
```

Check `http://YOUR_MONITORING_SERVER:9090/targets` to confirm all targets show **UP**.

---

## Configuration

### prometheus.yml

The global scrape interval is **15 seconds**. Each `job_name` maps to one type of exporter and uses `file_sd_configs` to load its targets from a separate YAML file.

Using `file_sd_configs` (file-based service discovery) means Prometheus watches the target files for changes and reloads them automatically — you never need to restart Prometheus just to add or remove a server.

### Target files

Each file in `config/targets/` follows this format:

```yaml
- targets:
    - "SERVER_IP:PORT"

  labels:
    server: descriptive-name
    env: production
    role: service-type
```

Labels defined here are attached to **every metric** scraped from that target. They appear in Grafana and in alert annotations as `$labels.server`, `$labels.env`, etc.

---

## Adding a New Server

**1. Install the appropriate exporter on the new server** (see `exporters/README.md`).

**2. Add the server to the relevant target file.** For example, to add a second app server for node metrics:

```yaml
# config/targets/node.yml
- targets:
    - "192.168.1.10:9100"   # existing server
    - "192.168.1.20:9100"   # new server

  labels:
    env: production
```

Or as a separate entry with different labels:

```yaml
- targets:
    - "192.168.1.10:9100"
  labels:
    server: web-01
    env: production

- targets:
    - "192.168.1.20:9100"
  labels:
    server: db-01
    env: production
```

**3. Prometheus picks up the change automatically** — no restart or reload needed.

Verify the new target appears at `http://YOUR_MONITORING_SERVER:9090/targets`.

---

## Adding a New Exporter Type

If you add a new type of exporter (e.g. Elasticsearch), you need to update `prometheus.yml` and create a target file:

**1. Add a scrape job to `config/prometheus.yml`:**

```yaml
  - job_name: elasticsearch
    file_sd_configs:
      - files:
          - /etc/prometheus/targets/elasticsearch.yml
```

**2. Create `config/targets/elasticsearch.yml`:**

```yaml
- targets:
    - "YOUR_SERVER_IP:9114"

  labels:
    server: es-01
    env: production
    role: elasticsearch
```

**3. Reload Prometheus** (required when `prometheus.yml` itself changes):

```bash
curl -X POST http://localhost:9090/-/reload
```

> The `--web.enable-lifecycle` flag in `docker-compose.yml` enables this reload endpoint.

---

## Verifying Metrics

Open the Prometheus UI at `http://YOUR_MONITORING_SERVER:9090/graph` and run test queries:

```promql
# Are all node exporters up?
up{job="node"}

# CPU idle % per server
avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100

# Is Redis up?
redis_up

# HTTP probe results
probe_success{job="blackbox"}
```

If a target shows `DOWN`, check:
1. The exporter is running on the target server: `curl http://SERVER_IP:PORT/metrics`
2. The port is open in the server's firewall
3. Prometheus can reach the server (no network ACL blocking port)
