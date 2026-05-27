import json
import os
import re
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": ["http://127.0.0.1:5000", "http://localhost:5000"]}})
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
print("Client initialized OK")

def parse_whatsapp(text):
    pattern = r'\[?(?:(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4}),?\s+)?(\d{1,2}:\d{2}(?::\d{2})?(?:\s?[AP]M)?)\]?\s*-?\s*([^:]+):\s+(.+)'
    messages = []
    for line in text.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        m = re.match(pattern, line)
        if m:
            messages.append({
                "date": m.group(1) or "unknown",
                "time": m.group(2),
                "sender": m.group(3).strip(),
                "text": m.group(4).strip()
            })
    return messages

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    print("ANALYZE HIT")
    data = request.json
    chat_text = data.get('chat', '')
    messages = parse_whatsapp(chat_text)

    if not messages:
        formatted = chat_text
    else:
        formatted = "\n".join([f"[{m['sender']}]: {m['text']}" for m in messages])

    senders = list(dict.fromkeys([m['sender'] for m in messages])) if messages else []

    prompt = f"""You are a conversation intelligence analyst. Analyze this chat conversation deeply.

CONVERSATION:
{formatted}

SENDERS DETECTED: {', '.join(senders) if senders else 'unknown'}

Return ONLY a raw JSON object with this exact structure, no markdown, no explanation:
{{
  "summary": {{
    "tldr": "2-3 sentence summary of what this conversation is actually about",
    "vibe": "one-word or short phrase describing overall vibe",
    "carried_by": "name of person who carried the conversation, or balanced",
    "health_score": 7,
    "key_moments": "1-2 sentences on where the emotional tone shifted"
  }},
  "people": [
    {{
      "name": "sender name",
      "message_count": 10,
      "interest": 7,
      "effort": 6,
      "emotions": ["affectionate", "anxious"],
      "intents": ["checking in", "seeking validation"]
    }}
  ],
  "timeline": [
    {{"score": 0.5}},
    {{"score": -0.2}}
  ],
  "flags": {{
    "red": ["specific red flag"],
    "green": ["specific green flag"]
  }}
}}

Rules:
- interest and effort are 1-10 scores
- timeline score is -1 (very negative) to +1 (very positive), one entry per message
- emotions: pick from [happy, sad, angry, anxious, affectionate, neutral, hurt, excited, sarcastic, dismissive]
- intents: pick from [venting, reassuring, deflecting, apologizing, flirting, checking in, making plans, guilt-tripping, teasing, complaining]
- Be honest. Don't soften red flags.
"""

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1500
        )
        raw = response.choices[0].message.content.strip()
        print("GROQ RAW:", raw[:200])
        # strip markdown code fences if present
        raw = re.sub(r'^```json|^```|```$', '', raw, flags=re.MULTILINE).strip()
        result = json.loads(raw)
        return jsonify(result)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Analysis failed: {str(e)}"}), 500

if __name__ == '__main__':
     app.run(debug=False, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))