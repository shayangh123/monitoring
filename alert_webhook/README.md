# Alert Webhook

A lightweight **FastAPI** service that receives Grafana alert webhooks and delivers notifications to **Bale messenger** and **Kavenegar SMS**.

---

## How It Works

```
Grafana fires alert
       │
       │  POST /webhook  (JSON)
       ▼
  FastAPI (main.py)
       │
       ├── Log the alert (title, state, per-alert labels)
       │
       ├── send_bale()          ← all alerts → Bale bot message
       │
       └── send_sms_kavenegar() ← only alerts matching SMS_ALERT_KEYWORDS
                                   (default: "server", "DRF")
```

SMS is intentionally filtered to avoid noise. Only critical infrastructure alerts (server down, DRF down) trigger an SMS. All alerts go to Bale.

---

## Setup

```bash
cp .env.example .env
nano .env          # fill in your credentials
docker compose up -d

# Health check
curl http://localhost:8000/health
# → {"status": "ok"}
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BALE_TOKEN` | Yes | Bot token from BotFather on Bale |
| `BALE_CHAT` | Yes | Chat or group ID to send messages to |
| `KAVENEGAR_API` | Yes | API key from kavenegar.com |
| `KAVENEGAR_FROM` | Yes | Registered sender number |
| `KAVENEGAR_TO` | Yes | Comma-separated recipient numbers |

**To get the Bale chat ID:** add the bot to a group, send a message, then call:
```
https://tapi.bale.ai/bot{TOKEN}/getUpdates
```

---

## Test Manually

```bash
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Alert",
    "state": "firing",
    "alerts": [{
      "status": "firing",
      "labels": {
        "alertname": "server",
        "instance": "192.168.1.10:9100",
        "severity": "critical"
      },
      "annotations": {
        "summary": "Server is DOWN",
        "description": "node_exporter unreachable"
      }
    }]
  }'
```

---

## Notification Format

Messages are formatted in Persian with emoji status indicators and a Jalali (Solar Hijri) timestamp:

```
🔴 خطایی رخ داده است
عنوان    : Test Alert
──────────────────────────────
نام هشدار : server
سرویس     : 192.168.1.10:9100
شدت       : بحرانی 🚨
خلاصه     : Server is DOWN
توضیحات   : node_exporter unreachable

🕐 1403/04/07 - 14:23
```

---

## Adding Notification Channels

### Telegram

Uncomment the Telegram section in `main.py` and add to `.env`:

```
TELEGRAM_TOKEN=your_bot_token
TELEGRAM_CHAT=your_chat_id
TELEGRAM_PROXY=http://proxy-ip:port   # optional, for restricted networks
```

Then call `send_telegram(payload)` inside `handle_alert()`.

### Email (SMTP)

Uncomment the email section in `main.py` and add to `.env`:

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASS=your_app_password
EMAIL_FROM=you@gmail.com
EMAIL_TO=admin@example.com
```

Then call `send_email(payload)` inside `handle_alert()`.

### SMS Filter

To change which alerts trigger an SMS, edit `SMS_ALERT_KEYWORDS` in `main.py`:

```python
SMS_ALERT_KEYWORDS = ["server", "DRF"]  # alert names containing these → SMS
```

---

## Wire to Grafana

1. Grafana → **Alerting → Contact points → Add contact point**
   - Name: `webhook`
   - Integration: Webhook
   - URL: `http://YOUR_MONITORING_SERVER:8000/webhook`

2. Grafana → **Alerting → Notification policies**
   - Set default contact point to `webhook`
