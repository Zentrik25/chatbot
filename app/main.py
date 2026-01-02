# main.py
from fastapi import FastAPI, Request, HTTPException
from dotenv import load_dotenv
import os
import httpx
import random

# ─────────────────────────────────────
# LOAD ENV
# ─────────────────────────────────────
load_dotenv()  # loads local .env if exists

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")

if not VERIFY_TOKEN or not WHATSAPP_TOKEN or not PHONE_NUMBER_ID:
    raise RuntimeError("Missing environment variables")

app = FastAPI()

# ─────────────────────────────────────
# HEALTHCHECK
# ─────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok"}

# ─────────────────────────────────────
# WEBHOOK VERIFICATION (GET)
# ─────────────────────────────────────
@app.get("/webhook")
async def verify_webhook(request: Request):
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    print("🔍 VERIFY REQUEST:", mode, token)

    if mode == "subscribe" and token == VERIFY_TOKEN:
        print("✅ WEBHOOK VERIFIED")
        return int(challenge)

    raise HTTPException(status_code=403, detail="Verification failed")

# ─────────────────────────────────────
# RECEIVE MESSAGES (POST)
# ─────────────────────────────────────
@app.post("/webhook")
async def receive_message(request: Request):
    print("🔥 POST /webhook HIT")
    data = await request.json()
    print("📩 RAW PAYLOAD:", data)

    messages = []

    # Handle normal Meta webhook format
    try:
        entries = data.get("entry")
        if entries:
            for entry in entries:
                changes = entry.get("changes", [])
                for change in changes:
                    value = change.get("value", {})
                    msgs = value.get("messages", [])
                    messages.extend(msgs)
        else:
            # fallback for test payload format (dashboard)
            value = data.get("value", {})
            msgs = value.get("messages", [])
            messages.extend(msgs)
    except Exception as e:
        print("❌ ERROR parsing payload:", repr(e))
        return {"status": "error"}

    if not messages:
        print("⚠️ No messages in payload, ignoring")
        return {"status": "ignored"}

    for message in messages:
        sender = message.get("from")
        user_msg = message.get("text", {}).get("body", "menu")

        print("👤 FROM:", sender)
        print("💬 MESSAGE:", user_msg)

        reply = generate_response(user_msg)
        await send_whatsapp_message(sender, reply)

    return {"status": "ok"}

# ─────────────────────────────────────
# RESPONSE LOGIC
# ─────────────────────────────────────
def generate_response(user_input):
    text = user_input.strip().lower()

    if text in ["hi", "hello", "menu"]:
        return {
            "type": "buttons",
            "body": random.choice([
                "👋 Welcome to Zentrik Solutions!",
                "🚀 Grow your business via WhatsApp!",
                "🎯 Reach thousands through our channels",
            ]),
            "buttons": [
                "📦 View Packages",
                "📣 See Our Channels",
                "💳 Payment Info"
            ]
        }

    if text == "📦 view packages":
        return {
            "type": "text",
            "body": (
                "📦 PACKAGES\n\n"
                "🌱 Starter — $5/day — 1 Channel\n"
                "🚀 Growth — $10/day — 3 Channels\n"
                "🏆 Pro — $20/day — 10 Channels"
            )
        }

    if text == "📣 see our channels":
        return {
            "type": "text",
            "body": (
                "📣 OUR CHANNELS\n\n"
                "• Zimbabwe Jobs\n"
                "• Zimbabwe Deals\n"
                "• Zimbabwe News\n\n"
                "Reply *menu* to continue"
            )
        }

    if text == "💳 payment info":
        return {
            "type": "text",
            "body": (
                "💳 PAYMENT OPTIONS\n"
                "- EcoCash: 0773 934 610\n"
                "- Innbucks / Mukuru\n\n"
                "Send proof after payment"
            )
        }

    return {
        "type": "text",
        "body": "🤖 I didn’t understand that. Reply *menu*."
    }

# ─────────────────────────────────────
# SEND MESSAGE TO WHATSAPP
# ─────────────────────────────────────
async def send_whatsapp_message(to, payload):
    url = f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages"

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }

    if payload["type"] == "text":
        data = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {
                "body": payload["body"]
            }
        }

    elif payload["type"] == "buttons":
        data = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {
                    "text": payload["body"]
                },
                "action": {
                    "buttons": [
                        {
                            "type": "reply",
                            "reply": {
                                "id": btn.lower().replace(" ", "_"),
                                "title": btn
                            }
                        } for btn in payload["buttons"][:3]
                    ]
                }
            }
        }

    else:
        print("⚠️ Unsupported payload")
        return

    async with httpx.AsyncClient() as client:
        res = await client.post(url, headers=headers, json=data)
        print("📤 META STATUS:", res.status_code)
        print("📤 META RESPONSE:", res.text)

# ─────────────────────────────────────
# RUN LOCALLY
# ─────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), reload=True)
