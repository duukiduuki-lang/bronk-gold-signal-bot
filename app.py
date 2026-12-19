import os
import logging
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")

def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        raise RuntimeError("Telegram credentials are not configured")
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    response = requests.post(
        url,
        json={"chat_id": CHAT_ID, "text": text},
        timeout=8,
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("ok"):
        raise RuntimeError("Telegram API returned an unsuccessful response")

@app.get("/")
def health():
    return jsonify({"status": "ok", "service": "XAUUSD signal relay", "trading": "signals_only"})

@app.post("/webhook")
def webhook():
    if not WEBHOOK_SECRET:
        return jsonify({"error": "server secret not configured"}), 503

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "expected JSON"}), 400

    if data.get("secret") != WEBHOOK_SECRET:
        return jsonify({"error": "unauthorized"}), 401

    symbol = str(data.get("symbol", "XAUUSD"))
    side = str(data.get("side", "")).upper()
    if side not in ("BUY", "SELL"):
        return jsonify({"error": "invalid side"}), 400
    if "XAUUSD" not in symbol.upper():
        return jsonify({"error": "only XAUUSD signals are accepted"}), 400

    try:
        entry = float(data["entry"])
        sl = float(data["sl"])
        tp = float(data["tp"])
        rr = float(data.get("rr", 2))
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "entry/sl/tp must be numeric"}), 400

    if not all(map(lambda x: x == x and abs(x) != float("inf"), [entry, sl, tp, rr])):
        return jsonify({"error": "non-finite numeric value"}), 400

    if side == "BUY" and not (sl < entry < tp):
        return jsonify({"error": "invalid BUY price levels"}), 400
    if side == "SELL" and not (tp < entry < sl):
        return jsonify({"error": "invalid SELL price levels"}), 400

    timeframe = str(data.get("timeframe", "5"))
    message = (
        f"🟡 XAUUSD SIGNAL — {side}\n"
        f"Timeframe: M{timeframe}\n"
        f"Entry: {entry}\n"
        f"Stop Loss: {sl}\n"
        f"Take Profit: {tp}\n"
        f"Risk/Reward: 1:{rr:g}\n\n"
        "⚠️ Сургалтын/туршилтын сигнал. Автомат захиалга нээхгүй. "
        "Орох эсэхээ өөрөө шалгана уу."
    )

    try:
        send_telegram(message)
    except Exception:
        logging.exception("Telegram delivery failed")
        return jsonify({"error": "telegram delivery failed"}), 502

    return jsonify({"status": "sent"}), 200

if __name__ == "__main__":
    # Local testing only. Public webhook deployment must use HTTPS on port 443.
    app.run(host="127.0.0.1", port=5000, debug=False)
