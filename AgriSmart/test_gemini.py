
import os
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv(".env", override=True)
key = os.getenv("GEMINI_API_KEY", "").strip()

url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent"

data = {
    "contents": [{
        "parts": [{"text": "Say hello"}]
    }]
}

req = urllib.request.Request(
    url,
    data=json.dumps(data).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": key
    },
    method="POST"
)

try:
    with urllib.request.urlopen(req, timeout=60) as response:
        result = json.loads(response.read().decode())
        print("SUCCESS: Gemini connected!")
        print(result["candidates"][0]["content"]["parts"][0]["text"])
except urllib.error.HTTPError as e:
    print("HTTP ERROR:", e.code)
    print(e.read().decode())
except Exception as e:
    print("CONNECTION ERROR:", str(e))
