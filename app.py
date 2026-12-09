from flask import Flask, request, abort
import os
import hmac
import hashlib
import logging
import requests

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Environment variables
VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "my_test_token")
APP_SECRET = os.environ.get("WHATSAPP_APP_SECRET")
ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN")
PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")


def verify_signature(payload: bytes, signature: str) -> bool:
    if not APP_SECRET or not signature:
        return False
    expected = "sha256=" + hmac.new(
        APP_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def send_whatsapp_message(to: str, text: str) -> bool:
    if not ACCESS_TOKEN or not PHONE_NUMBER_ID:
        logger.error("ACCESS_TOKEN or PHONE_NUMBER_ID missing")
        return False

    url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text}
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        logger.info(f"Message sent to {to}")
        return True
    except Exception as e:
        logger.error(f"Failed to send message: {e}")
        return False


@app.route("/", methods=["GET"])
def home():
    return "WhatsApp AI Agent is running!", 200


@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        logger.info("Webhook verified")
        return challenge, 200

    return "Verification failed", 403


@app.route("/webhook", methods=["POST"])
def receive_message():
    signature = request.headers.get("X-Hub-Signature-256", "")
    if not verify_signature(request.data, signature):
        logger.warning("Invalid signature")
        abort(403)

    data = request.get_json(silent=True) or {}
    logger.info(f"Webhook received: {data}")

    try:
        entry = data.get("entry", [])
        if not entry:
            return "EVENT_RECEIVED", 200

        changes = entry[0].get("changes", [])
        if not changes:
            return "EVENT_RECEIVED", 200

        value = changes[0].get("value", {})
        messages = value.get("messages", [])

        if not messages:
            return "EVENT_RECEIVED", 200

        message = messages[0]
        from_number = message.get("from")
        msg_type = message.get("type")

        if msg_type == "text":
            user_text = message.get("text", {}).get("body", "").strip()
            logger.info(f"From {from_number}: {user_text}")

            # Temporary reply (we will connect real AI later)
            reply = f"You said: *{user_text}*\n\nAI is coming soon..."
            send_whatsapp_message(from_number, reply)
        else:
            send_whatsapp_message(from_number, "I only understand text messages for now.")

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)

    return "EVENT_RECEIVED", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
