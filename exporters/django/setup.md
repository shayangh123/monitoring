# Django / DRF Metrics Setup

`django-prometheus` instruments your Django app and exposes a `/metrics` endpoint that Prometheus can scrape. It tracks HTTP request counts, latency histograms, database query counts, and more.

---

## Step 1 — Install

```bash
pip install django-prometheus
```

Add to `requirements.txt`:

```
django-prometheus
```

---

## Step 2 — settings.py

Add `django_prometheus` as the **first** app in `INSTALLED_APPS`:

```python
INSTALLED_APPS = [
    "django_prometheus",   # must be first
    "django.contrib.admin",
    "django.contrib.auth",
    # ... rest of your apps
]
```

Wrap your `MIDDLEWARE` list with the two Prometheus middlewares — one at the very top, one at the very bottom:

```python
MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",  # first
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",   # last
]
```

---

## Step 3 — urls.py

Include the metrics URL in your root `urlpatterns`. The endpoint will be available at `/metrics`:

```python
from django.urls import path, include

urlpatterns = [
    path("", include("django_prometheus.urls")),  # exposes /metrics
    path("admin/", admin.site.urls),
    # ... your routes
]
```

---

## Step 4 — Verify

Restart your Django app and check the endpoint:

```bash
curl http://your-server:8000/metrics
```

You should see output like:

```
# HELP django_http_requests_total_by_method_total ...
# TYPE django_http_requests_total_by_method_total counter
django_http_requests_total_by_method_total{method="GET"} 42.0
...
```

---

## Step 5 — Register in Prometheus

Add the server to `prometheus/config/targets/django.yml`:

```yaml
- targets:
    - "your-app.example.com"

  labels:
    server: app-prod
    env: production
    role: django
```

> The `django` job in `prometheus.yml` uses a `relabel_config` to set `instance` from the `server` label, so your dashboard will show the server name rather than the raw hostname.

---

## Available Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `django_http_requests_total_by_method_total` | Counter | Requests by HTTP method |
| `django_http_requests_total_by_transport_total` | Counter | Requests by transport (http/https) |
| `django_http_responses_total_by_status_total` | Counter | Responses by status code |
| `django_http_requests_latency_seconds` | Histogram | Request latency distribution |
| `django_db_execute_total` | Counter | DB query count by vendor |
| `django_migrations_applied_total` | Gauge | Number of applied migrations |

**Useful PromQL queries:**

```promql
# Request rate (req/sec)
rate(django_http_requests_total_by_method_total[5m])

# Error rate (5xx responses)
rate(django_http_responses_total_by_status_total{status=~"5.."}[5m])

# p95 request latency
histogram_quantile(0.95, rate(django_http_requests_latency_seconds_bucket[5m]))

# DB query rate
rate(django_db_execute_total[5m])
```
