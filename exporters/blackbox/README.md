# Blackbox Exporter

The blackbox exporter performs **synthetic probes** from the monitoring server to check whether external HTTP endpoints, TCP ports, or hosts are reachable. Unlike other exporters which run on the target server, this one runs on the **monitoring server** and probes from the outside.

---

## Deploy

```bash
# Run on the monitoring server (not on target servers)
docker compose --profile blackbox_exporter up -d

# Verify
curl "http://localhost:9115/probe?target=https://example.com&module=http_2xx"
```

---

## Probe Modules

Defined in `blackbox.yml`:

| Module | Prober | What it checks |
|--------|--------|----------------|
| `http_2xx` | HTTP | Endpoint returns a 2xx response |
| `tcp_connect` | TCP | TCP port is open and accepting connections |
| `ping` | ICMP | Host responds to ping |

---

## How Prometheus Uses It

The blackbox exporter works differently from other exporters. Instead of Prometheus scraping `blackbox_exporter:9115/metrics` directly, Prometheus tells the blackbox exporter **which URL to probe** via URL parameters.

This is handled by the `relabel_configs` in `prometheus/config/prometheus.yml`:

```yaml
- job_name: blackbox
  metrics_path: /probe
  params:
    module: [http_2xx]
  file_sd_configs:
    - files:
        - /etc/prometheus/targets/blackbox.yml
  relabel_configs:
    # The target address becomes the probe URL
    - source_labels: [__address__]
      target_label: __param_target
    # Keep the target URL as the instance label
    - source_labels: [__param_target]
      target_label: instance
    # Always send the probe request to the blackbox exporter
    - target_label: __address__
      replacement: blackbox_exporter:9115
```

So when `prometheus/config/targets/blackbox.yml` lists `https://example.com`, Prometheus scrapes:

```
http://blackbox_exporter:9115/probe?target=https://example.com&module=http_2xx
```

---

## Register Endpoints to Probe

Add URLs to `prometheus/config/targets/blackbox.yml`:

```yaml
- targets:
    - https://your-app.example.com
    - https://your-app-dev.example.com

  labels:
    env: production
    role: api

- targets:
    - https://your-panel.example.com

  labels:
    env: production
    role: website
```

---

## Key Metrics

| Metric | Description |
|--------|-------------|
| `probe_success` | 1 = probe succeeded, 0 = failed |
| `probe_duration_seconds` | Total time for the probe |
| `probe_http_status_code` | HTTP status code returned |
| `probe_http_ssl` | 1 if SSL was used |
| `probe_ssl_earliest_cert_expiry` | Unix timestamp of earliest cert expiry |

**Useful PromQL queries:**

```promql
# Is the endpoint up?
probe_success{job="blackbox"}

# SSL certificate expires in less than 7 days
(probe_ssl_earliest_cert_expiry - time()) / 86400 < 7

# Response time
probe_duration_seconds{job="blackbox"}
```
