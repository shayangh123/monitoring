# Nginx Exporter Setup

The `nginx-prometheus-exporter` scrapes Nginx's built-in `stub_status` page and converts it to Prometheus metrics.

---

## Step 1 — Enable stub_status in Nginx

Copy the snippet to your Nginx snippets directory:

```bash
sudo cp nginx-status.conf /etc/nginx/snippets/nginx-status.conf
```

Include it in every `server` block you want to monitor:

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

Reload Nginx:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

Verify the page is accessible:

```bash
curl http://localhost/nginx_status
# Active connections: 3
# server accepts handled requests
#  10 10 25
# Reading: 0 Writing: 1 Waiting: 2
```

---

## Step 2 — Start the Exporter

```bash
# HTTP site
docker compose --profile nginx up -d

# HTTPS site
docker compose --profile nginx_ssl up -d

# Verify
curl http://localhost:9113/metrics | grep nginx_up
```

---

## Step 3 — Register in Prometheus

Add the server to `prometheus/config/targets/nginx.yml`:

```yaml
- targets:
    - "YOUR_SERVER_IP:9113"

  labels:
    server: web-01
    env: production
    role: nginx
```

---

## Available Metrics

| Metric | Description |
|--------|-------------|
| `nginx_up` | 1 if Nginx is reachable, 0 if not |
| `nginx_connections_active` | Currently active connections |
| `nginx_connections_reading` | Connections reading request header |
| `nginx_connections_writing` | Connections writing response |
| `nginx_connections_waiting` | Keep-alive idle connections |
| `nginx_http_requests_total` | Total requests handled |
