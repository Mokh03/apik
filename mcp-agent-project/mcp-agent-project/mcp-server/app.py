from flask import Flask, request, jsonify
import os, smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import os

# Load the .env file
load_dotenv()

app = Flask(__name__)

# ── AUTH (optional: enforced only if set) ─────────────────────────────────────
# DO NOT hard-code your key. Set MCP_EMAIL_API_KEY in the environment.
API_KEY = os.getenv("MCP_EMAIL_API_KEY")

# ── SMTP (dev: MailHog; prod: your SMTP) ─────────────────────────────────────
SMTP_HOST = os.getenv("SMTP_HOST", "localhost")
SMTP_PORT = int(os.getenv("SMTP_PORT", "1025"))       # MailHog default
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_STARTTLS = os.getenv("SMTP_STARTTLS", "false").lower() == "true"
FROM_ADDR = os.getenv("FROM_ADDR", "noreply@example.local")

# ── BASIC ROUTES (your existing ones) ─────────────────────────────────────────
@app.get("/")
def home():
    return jsonify(status="ok", message="MCP Flask"), 200

@app.get("/health")
def health():
    return jsonify(
        ok=True,
        endpoints=["/health", "/get_weather_forecast", "/send_email"],
        smtp={"host": SMTP_HOST, "port": SMTP_PORT, "starttls": SMTP_STARTTLS},
        auth_required=bool(API_KEY),
    ), 200

@app.post("/get_weather_forecast")
def get_weather_forecast():
    data = request.get_json(force=True) or {}
    location = data.get("location", "Unknown")
    date = data.get("date", "Unknown")
    return jsonify({
        "location": location,
        "date": date,
        "forecast": "Sunny with a chance of AI tools 🌤️"
    }), 200

# ── UTIL ──────────────────────────────────────────────────────────────────────
def _as_list(v):
    if v is None: return []
    if isinstance(v, (list, tuple)): return [str(x).strip() for x in v if str(x).strip()]
    return [p.strip() for p in str(v).split(",") if p.strip()]

# ── SECURE EMAIL ENDPOINT ─────────────────────────────────────────────────────
@app.post("/send_email")
def send_email():
    # Enforce API key only if configured
    if API_KEY:
        supplied = request.headers.get("X-API-Key") or (request.json or {}).get("api_key")
        if supplied != API_KEY:
            return jsonify(error="unauthorized", detail="invalid or missing API key"), 401

    data = request.get_json(force=True) or {}
    to = _as_list(data.get("to"))
    cc = _as_list(data.get("cc"))
    bcc = _as_list(data.get("bcc"))
    subject = (data.get("subject") or "").strip()
    body_text = (data.get("body_text") or data.get("body") or "").strip()
    body_html = (data.get("body_html") or "").strip()
    dry_run = bool(data.get("dry_run", False))

    if not to or not subject or (not body_text and not body_html):
        return jsonify(error="bad_request",
                       detail="missing 'to', 'subject', or body_text/body_html"), 400

    msg = MIMEMultipart("alternative")
    msg["From"] = FROM_ADDR
    msg["To"] = ", ".join(to)
    if cc: msg["Cc"] = ", ".join(cc)
    msg["Subject"] = subject
    if body_text: msg.attach(MIMEText(body_text, "plain", "utf-8"))
    if body_html: msg.attach(MIMEText(body_html, "html", "utf-8"))

    if dry_run:
        return jsonify(sent=False, dry_run=True, to=to, cc=cc, bcc=bcc,
                       subject=subject, has_text=bool(body_text), has_html=bool(body_html)), 200

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as s:
            if SMTP_STARTTLS: s.starttls()
            if SMTP_USER: s.login(SMTP_USER, SMTP_PASS)
            s.sendmail(FROM_ADDR, to + cc + bcc, msg.as_string())
        return jsonify(sent=True, to=to, cc=cc, bcc=bcc, subject=subject), 200
    except Exception as e:
        return jsonify(error="smtp_error", detail=str(e)), 502

if __name__ == "__main__":
    # Stays on port 5000 as you prefer
    app.run(host="0.0.0.0", port=5000, debug=False)
