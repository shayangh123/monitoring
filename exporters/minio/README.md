# MinIO Metrics Setup

MinIO ships with a built-in Prometheus metrics endpoint — no extra exporter container is needed. You only need to enable the endpoint via the MinIO systemd service configuration.

---

## Step 1 — Enable Public Metrics in systemd

Open the MinIO service file:

```bash
sudo nano /etc/systemd/system/minio.service
```

Add the following line inside the `[Service]` block (alongside any existing `Environment=` lines):

```ini
[Service]
Environment="MINIO_PROMETHEUS_AUTH_TYPE=public"
```

**Full example:**

```ini
[Unit]
Description=MinIO
After=network-online.target

[Service]
User=minio-user
Group=minio-user
Environment="MINIO_VOLUMES=/data"
Environment="MINIO_PROMETHEUS_AUTH_TYPE=public"
ExecStart=/usr/local/bin/minio server $MINIO_VOLUMES
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

---

## Step 2 — Reload and Restart

```bash
sudo systemctl daemon-reload
sudo systemctl restart minio
```

---

## Step 3 — Verify

```bash
curl http://localhost:9000/minio/v2/metrics/cluster
```

You should see a large block of Prometheus-formatted metrics starting with lines like:

```
# HELP minio_cluster_capacity_raw_free_bytes ...
# TYPE minio_cluster_capacity_raw_free_bytes gauge
minio_cluster_capacity_raw_free_bytes ...
```

---

## Step 4 — Register in Prometheus

Add the server to `prometheus/config/targets/minio.yml`:

```yaml
- targets:
    - "YOUR_SERVER_IP:9000"

  labels:
    server: minio-prod
    env: production
    role: minio
```

Prometheus uses the `metrics_path: /minio/v2/metrics/cluster` already configured in `prometheus.yml` for the `minio` job.
