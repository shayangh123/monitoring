import os
import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import jdatetime
import httpx
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Grafana Webhook Receiver")

BALE_TOKEN = os.environ["BALE_TOKEN"]
BALE_CHAT = os.environ["BALE_CHAT"]

KAVENEGAR_API = os.environ["KAVENEGAR_API"]
KAVENEGAR_FROM = os.environ["KAVENEGAR_FROM"]
KAVENEGAR_TO = os.environ.get("KAVENEGAR_TO", "").split(",")

SMS_ALERT_KEYWORDS = ["server", "DRF"]

STATUS_TEXT = {
    "firing": "🔴 خطایی رخ داده است",
    "alerting": "🔴 خطایی رخ داده است",
    "resolved": "✅ خطا رفع شد",
    "pending": "🟡 در حال بررسی",
    "no_data": "⚫ داده‌ای دریافت نشد",
}
SEV_TEXT = {
    "critical": "بحرانی 🚨",
    "warning": "هشدار ⚠️",
    "info": "اطلاعاتی ℹ️",
}


@app.post("/webhook")
async def receive_alert(request: Request):
    payload = await request.json()
    logger.info("Alert received: state=%s title=%s", payload.get("state"), payload.get("title"))
    handle_alert(payload)
    return JSONResponse({"status": "ok"})


@app.get("/health")
async def health():
    return {"status": "ok"}


def alert_matches_sms_filter(alert: dict) -> bool:
    alertname = alert.get("labels", {}).get("alertname", "").lower()
    return any(keyword.lower() in alertname for keyword in SMS_ALERT_KEYWORDS)


def handle_alert(payload: dict):
    title = payload.get("title", "Unknown Alert")
    state = payload.get("state", "unknown")
    alerts = payload.get("alerts", [])

    logger.info("=" * 50)
    logger.info("Title   : %s", title)
    logger.info("State   : %s", state)
    logger.info("Alerts  : %d", len(alerts))
    for a in alerts:
        labels = a.get("labels", {})
        ann = a.get("annotations", {})
        logger.info("  [%s] %s — %s",
                    a.get("status", ""),
                    labels.get("alertname", ""),
                    ann.get("summary", ""))
    logger.info("=" * 50)

    send_bale(payload)
    # send_email(payload)

    sms_alerts = [a for a in alerts if alert_matches_sms_filter(a)]
    if sms_alerts:
        sms_payload = {**payload, "alerts": sms_alerts}
        send_sms_kavenegar(sms_payload)
    else:
        logger.info("No server/drf alerts in this batch — skipping SMS")


def build_text(payload: dict) -> str:
    title = payload.get("title", "هشدار گرافانا")
    state = payload.get("state", "unknown").lower()
    alerts = payload.get("alerts", [])

    status_line = STATUS_TEXT.get(state, f"❓ وضعیت نامشخص ({state})")
    lines = [status_line, f"عنوان    : {title}"]

    for a in alerts:
        labels = a.get("labels", {})
        ann = a.get("annotations", {})
        sev = labels.get("severity", "")

        lines += [
            "─" * 30,
            f"نام هشدار : {labels.get('alertname', '-')}",
            f"سرویس     : {labels.get('instance', labels.get('job', '-'))}",
            f"شدت       : {SEV_TEXT.get(sev, sev or '-')}",
        ]
        if ann.get("summary"):
            lines.append(f"خلاصه     : {ann['summary']}")
        if ann.get("description"):
            lines.append(f"توضیحات   : {ann['description']}")

    now = jdatetime.datetime.now()
    lines.append(f"\n🕐 {now.strftime('%Y/%m/%d - %H:%M')}")
    return "\n".join(lines)


def send_bale(payload: dict):
    text = build_text(payload)
    url = f"https://tapi.bale.ai/bot{BALE_TOKEN}/sendMessage"
    data = {"chat_id": BALE_CHAT, "text": text,
            "parse_mode": "HTML", "disable_web_page_preview": True}
    try:
        with httpx.Client(timeout=10) as client:
            r = client.post(url, json=data)
            r.raise_for_status()
        logger.info("Bale sent ok")
    except Exception as e:
        logger.error("Bale error: %s", e)


# ─────────────────────────────────────────
#  Telegram (optional — uncomment to enable)
# ─────────────────────────────────────────

# TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
# TELEGRAM_CHAT  = os.environ["TELEGRAM_CHAT"]
# TELEGRAM_PROXY = os.environ.get("TELEGRAM_PROXY")  # "http://proxy-ip:port"
#
# def send_telegram(payload: dict):
#     text = build_text(payload)
#     url  = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
#     data = {"chat_id": TELEGRAM_CHAT, "text": text,
#             "parse_mode": "HTML", "disable_web_page_preview": True}
#     try:
#         with httpx.Client(proxy=TELEGRAM_PROXY, timeout=10) as client:
#             r = client.post(url, json=data)
#             r.raise_for_status()
#         logger.info("Telegram sent ok")
#     except Exception as e:
#         logger.error("Telegram error: %s", e)


# ─────────────────────────────────────────
#  Email / SMTP (optional — uncomment to enable)
# ─────────────────────────────────────────

# import smtplib
# from email.mime.text import MIMEText
#
# SMTP_HOST  = os.environ["SMTP_HOST"]
# SMTP_PORT  = int(os.environ.get("SMTP_PORT", 587))
# SMTP_USER  = os.environ["SMTP_USER"]
# SMTP_PASS  = os.environ["SMTP_PASS"]
# EMAIL_FROM = os.environ["EMAIL_FROM"]
# EMAIL_TO   = os.environ.get("EMAIL_TO", "").split(",")
#
# def send_email(payload: dict):
#     subject = f"[{payload.get('state','').upper()}] {payload.get('title','Alert')}"
#     body    = build_text(payload)
#     msg     = MIMEText(body, "plain", "utf-8")
#     msg["Subject"] = subject
#     msg["From"]    = EMAIL_FROM
#     msg["To"]      = ", ".join(EMAIL_TO)
#     try:
#         with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as s:
#             s.starttls()
#             s.login(SMTP_USER, SMTP_PASS)
#             s.sendmail(EMAIL_FROM, EMAIL_TO, msg.as_string())
#         logger.info("Email sent ok")
#     except Exception as e:
#         logger.error("Email error: %s", e)


def send_sms_kavenegar(payload: dict):
    text = build_text(payload)
    try:
        from kavenegar import KavenegarAPI
        api = KavenegarAPI(KAVENEGAR_API)
        params = {
            "sender": KAVENEGAR_FROM,
            "receptor": ",".join(KAVENEGAR_TO),
            "message": text,
        }
        api.sms_send(params)
        logger.info("SMS sent ok")
    except Exception as e:
        logger.error("Kavenegar error: %s", e)
