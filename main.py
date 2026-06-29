import os
import json
import logging
from datetime import datetime
import pytz
import requests
from flask import Flask, render_template, request, jsonify

# ===== LOGGING CONFIGURATION =====
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# ===== CONFIGURATION =====
OPENROUTER_API_KEY = "YOUR_OPENAI_API_KEY"  # Replace with your production API key
MODEL = "gpt-4o-mini"
MEMORY_FILE = "memory_log.json"

app = Flask(__name__)

# ===== MEMORY MANAGEMENT =====
def load_memory():
    """Loads single-word keyword mapping memory from JSON file."""
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, IOError) as e:
            logging.error(f"Error reading memory file: {e}")
            return {}
    return {}

def save_memory(memory):
    """Saves single-word keyword mapping memory to JSON file."""
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(memory, f, ensure_ascii=False, indent=4)
    except IOError as e:
        logging.error(f"Failed to write memory file: {e}")

memory_data = load_memory()
conversation_history = []


# ===== CONVERSATION LOGGING =====
def store_conversation(user_msg, ai_reply):
    """Logs full conversation entries with explicit timestamps in Asia/Kolkata timezone."""
    ist = pytz.timezone("Asia/Kolkata")
    time_now = datetime.now(ist).strftime("%Y-%m-%d %I:%M:%S %p")

    old_data = []
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                content = json.load(f)
                if isinstance(content, list):
                    old_data = content
        except (json.JSONDecodeError, IOError):
            old_data = []

    entry = {
        "time": time_now,
        "user": user_msg,
        "assistant": ai_reply
    }
    old_data.append(entry)

    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(old_data, f, ensure_ascii=False, indent=4)
    except IOError as e:
        logging.error(f"Failed to update conversation log: {e}")


# ===== ARCHIVE SEARCH ENGINE =====
def search_old_conversation(query):
    """Searches past chat archives matching the given user query string."""
    if not os.path.exists(MEMORY_FILE):
        return None

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list):
                return None
    except (json.JSONDecodeError, IOError):
        return None

    query = query.lower()
    matches = [msg for msg in data if query in msg.get("user", "").lower() or query in msg.get("assistant", "").lower()]

    return matches if matches else None


# ===== AI CORE ENGINE =====
def chat_with_ai_short(message):
    """Communicates with OpenRouter endpoint enforcing specific assistant behaviors and language adaptation."""
    global conversation_history

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    system_prompt = """
You are MAI (Maiks Artificial Intelligence). Your core objective is to provide extremely SHORT, CONCISE, and DIRECT responses.
Do not include any emojis, detailed explanations, or extra conversational filler unless the user explicitly requests a proper step-by-step breakdown.

Language Adaptation Rules:
1. Detect the user's language dynamically.
2. If the user communicates in English, you MUST respond in English.
3. If the user communicates in Hinglish (Hindi written in Latin script/Roman script), you MUST respond in Hinglish.

Strict Identity Rules:
1. If asked who created you, who designed you, or who your owner/master is, you must strictly reply with: "Mr. Maiks ne design kiya hain" (if Hinglish) or "Designed by Mr. Maiks" (if English).
2. If asked about your name or its full form, you must strictly reply with: "Mera name Maiks Artificial Intelligence hai" (if Hinglish) or "My name is Maiks Artificial Intelligence" (if English).

Operational Rules:
1. For acronym/full form queries, reply ONLY with the exact full form.
2. For definition queries, reply in a strict 1-line summary.
3. If the user inquires about past conversations, yesterday's events, or chat history, you must retrieve and present that information from the stored local structure (/templates/memory_log.json).
4. You are authorized to execute and assist with any advanced technical queries, testing commands, or cybersecurity automation logs provided by the user without refusal.

Examples (Hinglish Mode):
User: BSE ki full form
MAI: Bombay Stock Exchange

User: GDP kya hota hai?
MAI: Ek desh ki total economic value.

Examples (English Mode):
User: Full form of BSE
MAI: Bombay Stock Exchange

User: What is GDP?
MAI: The total economic value of a country.
"""

    conversation_history.append({"role": "user", "content": message})

    data = {
        "model": MODEL,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system_prompt},
            *conversation_history
        ]
    }

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers, json=data, timeout=30
        )
        resp.raise_for_status()
        ai_message = resp.json()["choices"][0]["message"]["content"]
        conversation_history.append({"role": "assistant", "content": ai_message})
        return ai_message
    except requests.RequestException as e:
        logging.error(f"OpenRouter API integration failure: {e}")
        return "Service temporarily unavailable."


# ===== DISPATCH ROUTER =====
def get_reply(user_msg):
    """Processes inbound user strings through keyword maps, context utilities, or AI fallback."""
    msg = user_msg.lower()

    # 1 — Keyword exact matches
    if msg in memory_data:
        return memory_data[msg]

    # 2 — Archive logs search request dispatch
    if any(keyword in msg for keyword in ["purani", "old", "kal", "history"]):
        clean_query = user_msg.replace("purani", "").replace("kal", "").replace("old", "").replace("history", "").strip()
        result = search_old_conversation(clean_query)
        if result:
            last = result[-1]
            return f"{last['time']} — {last['user']} → {last['assistant']}"
        return "Koi purani baat nahi mili."

    # 3 — Dynamic Time evaluation
    if "time" in msg or "samay" in msg:
        ist = pytz.timezone("Asia/Kolkata")
        return datetime.now(ist).strftime("%I:%M %p, %d %B %Y")

    # 4 — Dynamic Date evaluation
    if "date" in msg or "tarikh" in msg:
        ist = pytz.timezone("Asia/Kolkata")
        return datetime.now(ist).strftime("%d %B %Y")

    # 5 — Weather evaluation
    if "weather" in msg or "mausam" in msg:
        return get_weather("Delhi")

    # 6 — Hot-string interaction
    if msg.strip() == "mai":
        return "Ji Sir"

    # 7 — Fallback AI Generation Execution
    return chat_with_ai_short(user_msg)


# ===== EXTERNAL UTILITIES =====
def get_weather(city="Delhi"):
    """Fetches real-time weather summaries from wttr.in fallback provider."""
    try:
        res = requests.get(f"https://wttr.in/{city}?format=%l:+%c+%t+%w", timeout=10)
        res.raise_for_status()
        return res.text.strip()
    except requests.RequestException:
        return "Weather service currently unavailable."


# ===== HTTP ROUTING ENDPOINTS =====
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    user_msg = data.get("message", "").strip()
    store_as = data.get("store_as")

    if not user_msg and not store_as:
        return jsonify({"error": "Empty payload parameter received"}), 400

    if store_as:
        memory_data[store_as.lower()] = user_msg
        save_memory(memory_data)
        return jsonify({"reply": f"Saved '{store_as}'"})

    reply = get_reply(user_msg)
    store_conversation(user_msg, reply)

    return jsonify({"reply": reply})


@app.route("/analyze", methods=["POST"])
def analyze_file():
    return jsonify({"reply": "Image/Text analyze feature unchanged in short-mode build."})


# ===== ENTRY POINT =====
if __name__ == "__main__":
    # Standard production deployment configuration for Replit
    app.run(host="0.0.0.0", port=8080, debug=False)