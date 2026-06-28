# Grafana

This directory contains Grafana configuration files that can be exported and re-imported to reproduce the monitoring setup.

---

## Directory Structure

```
grafana/
└── alert_rules/
    └── rules.yaml    # All alert rules, exported from Grafana
```

---

## Import Alert Rules

> **Before importing**, replace the datasource UID placeholder in `alert_rules/rules.yaml`.
> Find your Prometheus datasource UID in Grafana → **Connections → Data sources → Prometheus** → copy the UID from the URL or the datasource detail page.
> Then run:
> ```bash
> sed -i 's/YOUR_PROMETHEUS_DATASOURCE_UID/your-actual-uid/g' alert_rules/rules.yaml
> ```

1. Open Grafana → **Alerting → Alert rules**
2. Click the menu (⋮) → **Import**
3. Upload `alert_rules/rules.yaml`

This imports pre-built rules for:

| Alert | Triggers when |
|-------|--------------|
| Server down | `up{job="node"} == 0` for 1 minute |
| Nginx down | `nginx_up == 0` for 1 minute |
| Redis down | `redis_up == 0` for 1 minute |
| PostgreSQL down | `pg_up == 0` for 1 minute |
| Django / DRF down | `up{job="django"} == 0` for 1 minute |
| MinIO down | `up{job="minio"} == 0` for 1 minute |

All rules notify the `webhook` contact point, repeat every 5 minutes while firing.

---

## Export Alert Rules (keep in sync)

After modifying rules in Grafana, export them to keep this file up to date:

1. Grafana → **Alerting → Alert rules**
2. Click **Export all** → save as `grafana/alert_rules/rules.yaml`
3. Commit the updated file

---

## Recommended Community Dashboards

Import these from the Grafana dashboard library (Dashboards → Import → enter ID):

| ID | Name | Covers |
|----|------|--------|
| `1860` | Node Exporter Full | CPU, memory, disk, network |
| `9628` | PostgreSQL Database | Queries, connections, cache hit ratio |
| `763` | Redis Dashboard | Memory, commands/sec, keyspace |
| `9614` | Nginx | Requests, active connections, errors |
| `7587` | Blackbox Exporter | HTTP probe success, latency, SSL expiry |
| `17658` | Django Prometheus | Request rate, latency, error rate |
